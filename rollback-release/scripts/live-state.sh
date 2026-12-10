#!/usr/bin/env bash
# Read-only snapshot of what an environment is serving now and what it served before, so a
# rollback names exact targets ("alias live 35 -> 34", "image <sha> -> <prev sha>").
#
# Every AWS call below is a get/list/describe; nothing here changes an environment.
#
# usage:
#   live-state.sh --profile <aws profile> [--region us-east-2] [--versions 4]
#                 [--alias <function>[:<alias>]]...   functions invoked through an alias
#                 [--latest <function>]...            functions invoked unqualified ($LATEST)
#                 [--ecs <cluster>/<service>]...      ECS services
#                 [--cf <distribution id>]...         CloudFront distributions (recent invalidations)
#                 [--assets s3://<bucket>/<prefix>/_next/static/]...  Next.js build ids by upload time
#                 [--html <url>]...                   build id the page is serving now
#                 [--health <url>]...                 GET and print the body
set -euo pipefail

profile="" region="us-east-2" keep=4
aliases=() latests=() services=() dists=() assets=() pages=() healths=()

while [ $# -gt 0 ]; do
  case "$1" in
    --profile) profile="$2"; shift 2 ;;
    --region) region="$2"; shift 2 ;;
    --versions) keep="$2"; shift 2 ;;
    --alias) aliases+=("$2"); shift 2 ;;
    --latest) latests+=("$2"); shift 2 ;;
    --ecs) services+=("$2"); shift 2 ;;
    --cf) dists+=("$2"); shift 2 ;;
    --assets) assets+=("$2"); shift 2 ;;
    --html) pages+=("$2"); shift 2 ;;
    --health) healths+=("$2"); shift 2 ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "live-state: unknown argument $1" >&2; exit 2 ;;
  esac
done

aws_ro() { aws --profile "$profile" --region "$region" "$@"; }
need_profile() { [ -n "$profile" ] || { echo "live-state: --profile is required for AWS checks" >&2; exit 2; }; }

# The commit a deploy built: image tag (deploys tag images by commit SHA) or the zip's hash.
code_of() {
  local fn="$1" qualifier="$2" uri
  uri=$(aws_ro lambda get-function --function-name "$fn" --qualifier "$qualifier" \
        --query 'Code.ImageUri' --output text 2>/dev/null || true)
  if [ -n "$uri" ] && [ "$uri" != "None" ]; then
    echo "image ${uri##*:}"
  else
    echo "zip $(aws_ro lambda get-function-configuration --function-name "$fn" --qualifier "$qualifier" \
                 --query 'CodeSha256' --output text)"
  fi
}

if [ ${#aliases[@]} -gt 0 ]; then
  need_profile
  echo "## Functions behind an alias"
  for spec in "${aliases[@]}"; do
    fn="${spec%%:*}"; alias="live"; [ "$spec" != "$fn" ] && alias="${spec#*:}"
    read -r current weights < <(aws_ro lambda get-alias --function-name "$fn" --name "$alias" \
      --query '[FunctionVersion, RoutingConfig.AdditionalVersionWeights]' --output text | tr '\t' ' ')
    pc=$(aws_ro lambda get-provisioned-concurrency-config --function-name "$fn" --qualifier "$alias" \
      --query '[RequestedProvisionedConcurrentExecutions, Status]' --output text 2>/dev/null | tr '\t' ' ' || true)
    echo "### $fn  alias=$alias -> version $current  weights=${weights:-none}  pc=${pc:-none}"
    echo "| version | last modified | code | |"
    echo "|---|---|---|---|"
    # shellcheck disable=SC2016  # JMESPath literal, not a shell variable
    aws_ro lambda list-versions-by-function --function-name "$fn" \
      --query 'Versions[?Version!=`$LATEST`].[Version, LastModified]' --output text \
      | sort -n | tail -n "$keep" | while read -r v modified; do
          mark=""; [ "$v" = "$current" ] && mark="LIVE"
          echo "| $v | $modified | $(code_of "$fn" "$v") | $mark |"
        done
    echo
  done
fi

if [ ${#latests[@]} -gt 0 ]; then
  need_profile
  echo "## Functions on \$LATEST (no versions to point back to)"
  echo "| function | last modified | state | code |"
  echo "|---|---|---|---|"
  for fn in "${latests[@]}"; do
    meta=$(aws_ro lambda get-function-configuration --function-name "$fn" \
      --query '[LastModified, State, LastUpdateStatus]' --output text | tr '\t' ' ')
    # shellcheck disable=SC2016  # the literal qualifier $LATEST
    echo "| $fn | $meta | $(code_of "$fn" '$LATEST') |"
  done
  echo
fi

if [ ${#services[@]} -gt 0 ]; then
  need_profile
  echo "## ECS services"
  for spec in "${services[@]}"; do
    cluster="${spec%%/*}"; svc="${spec#*/}"
    echo "### $cluster/$svc"
    aws_ro ecs describe-services --cluster "$cluster" --services "$svc" \
      --query 'services[0].deployments[].[status, taskDefinition, rolloutState, runningCount, desiredCount]' \
      --output text | sed 's/^/deployment: /'
    td=$(aws_ro ecs describe-services --cluster "$cluster" --services "$svc" \
      --query 'services[0].taskDefinition' --output text)
    family_rev="${td##*/}"; family="${family_rev%%:*}"; rev="${family_rev##*:}"
    for r in "$rev" $((rev - 1)) $((rev - 2)); do
      [ "$r" -ge 1 ] || continue
      aws_ro ecs describe-task-definition --task-definition "$family:$r" \
        --query 'taskDefinition.[revision, status, registeredAt, containerDefinitions[0].image]' \
        --output text 2>/dev/null | sed 's/^/revision: /' || true
    done
    echo
  done
fi

if [ ${#dists[@]} -gt 0 ]; then
  need_profile
  echo "## CloudFront invalidations (newest first)"
  for d in "${dists[@]}"; do
    aws_ro cloudfront list-invalidations --distribution-id "$d" --max-items 3 \
      --query 'InvalidationList.Items[].[Id, Status, CreateTime]' --output text | grep -v '^None$' | sed "s/^/$d /"
  done
  echo
fi

if [ ${#assets[@]} -gt 0 ]; then
  need_profile
  echo "## Next.js build ids in the asset bucket (by upload time of _buildManifest.js)"
  for prefix in "${assets[@]}"; do
    aws_ro s3 ls "$prefix" | awk '/PRE/ {print $2}' | tr -d '/' | grep -E '^[A-Za-z0-9_-]{21}$' | while read -r id; do
      when=$(aws_ro s3 ls "${prefix%/}/$id/_buildManifest.js" 2>/dev/null | awk '{print $1" "$2}' || true)
      echo "${when:-unknown} $id"
    done | sort
  done
  echo
fi

if [ ${#pages[@]} -gt 0 ]; then
  echo "## Build id each page serves"
  for url in "${pages[@]}"; do
    # App Router pages carry the build id as "b":"<id>" in the RSC payload; Pages Router as buildId.
    id=$(curl -fsS "$url" | grep -oE '(\\"b\\":\\"|"buildId":")[A-Za-z0-9_-]{21}' | head -1 | grep -oE '[A-Za-z0-9_-]{21}$' || true)
    echo "$url -> ${id:-not found}"
  done
  echo
fi

if [ ${#healths[@]} -gt 0 ]; then
  echo "## Health"
  body=$(mktemp)
  for url in "${healths[@]}"; do
    code=$(curl -s -o "$body" -w '%{http_code}' "$url" || true)
    echo "$url -> $code $(head -c 300 "$body")"
  done
  rm -f "$body"
fi
