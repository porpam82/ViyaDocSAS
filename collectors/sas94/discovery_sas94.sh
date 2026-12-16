# Trusted collector library: identification -> discovery -> classification -> collection.
# This file is sourced only from the distributed collector, never from a SAS installation.
unset DISCOVERY_LOWER_INPUT DISCOVERY_LOWER_VALUE DISCOVERY_CATALOG_DIRECTORY DISCOVERY_CLOCK DISCOVERY_CLOCK_SCALE dscan_candidate_kind DISCOVERY_NATIVE_READY

discovery_add_root() {
  dr_kind=$1 dr_path=$2
  [ -n "$dr_path" ] || return
  if ! absolute_safe "$dr_path" || [ "$dr_path" = / ]; then
    event discovery_root not_available unsafe_or_overbroad_root "$dr_path"; return
  fi
  case "$OUTPUT_ROOT/" in "$dr_path/"*) event discovery_root failed output_inside_source "$dr_path"; return;; esac
  if ! readable_dir "$dr_path"; then event source_root not_available missing_unreadable_or_link "$dr_path"; return; fi
  # One physical directory may legitimately provide several input kinds. Do
  # not let a logs view suppress response/configuration parsers for that path.
  if S94_CHECK_ROOT=$dr_path S94_CHECK_KIND=$dr_kind awk -F '\t' '$1==ENVIRON["S94_CHECK_KIND"] && $2==ENVIRON["S94_CHECK_ROOT"] {found=1} END {exit !found}' "$S94_PRIVATE/discovery-roots"; then return; fi
  dr_count=$(wc -l < "$S94_PRIVATE/discovery-roots")
  if [ "$dr_count" -ge 64 ]; then event discovery_root partial root_limit_64 "$dr_path"; return; fi
  printf '%s\t%s\n' "$dr_kind" "$dr_path" >> "$S94_PRIVATE/discovery-roots"
}

discovery_path_in_roots() {
  S94_CHECK_PATH=$1 awk -F '\t' 'BEGIN {p=ENVIRON["S94_CHECK_PATH"]} p==$2 || index(p,$2 "/")==1 {found=1} END {exit !found}' "$S94_PRIVATE/discovery-roots"
}

discovery_signal() {
  # A signal records an observed association; it does not execute a discovered path.
  dg_path=$1 dg_type=$2 dg_relation=$3 dg_value=$4 dg_source=$5 dg_locator=$6
  clean_text "$dg_value" && absolute_safe "$dg_path" || return
  if [ "$dg_type" != unknown ]; then
    dg_root=$dg_path; [ ! -f "$dg_root" ] || dg_root=${dg_root%/*}
    printf 'hint\t%s\t%s\tcandidate\tcommand\t%s\t%s\t\n' "$dg_root" "$dg_type" "$dg_source" "$dg_locator" >> "$S94_PRIVATE/discovery-observations"
  fi
  printf 'link\t%s\t%s\t%s\tcommand\t%s\t%s\tconfirmed\t\n' "$dg_path" "$dg_relation" "$dg_value" "$dg_source" "$dg_locator" >> "$S94_PRIVATE/discovery-observations"
}

discovery_unlocated() {
  # Keep observable SAS-related processes/units even when no trustworthy local
  # configuration path is available. No synthetic filesystem path is invented.
  S94_DISC_KIND=$1 S94_DISC_NAME=$2 S94_DISC_ID=$3 S94_DISC_STATE=$4 S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    awk -f "$JSON_AWK" -f - > "$S94_PRIVATE/discovery-unlocated.jsonl" <<'AWK'
BEGIN {
  kind=ENVIRON["S94_DISC_KIND"]; name=ENVIRON["S94_DISC_NAME"]; ident=ENVIRON["S94_DISC_ID"]
  source=kind=="process" ? "ps -eo pid,ppid,user,comm" : "systemctl show selected_properties"
  ENVIRON["S94_SOURCE_KIND"]="command"
  item="{\"id\":" s94_string(ident) ",\"name\":" s94_string(name) ",\"state\":" s94_string(ENVIRON["S94_DISC_STATE"]) "}"
  value="{\"id\":" s94_string("runtime:" host ":" kind ":" ident) ",\"name\":" s94_string(name) ",\"type\":\"unknown\",\"role\":\"custom\",\"host\":" s94_string(host) ",\"evidence_kind\":\"runtime\",\"locality\":\"local\",\"scan_root_eligible\":false,\"paths\":{\"root\":null,\"installation\":null,\"configuration\":null},\"files\":[],\"logs\":[],\"processes\":" (kind=="process"?"[" item "]":"[]") ",\"services\":" (kind=="service"?"[" item "]":"[]") ",\"endpoints\":[],\"sources\":[" s94_source_json("SAS-related name observed; local configuration path unavailable",0) "],\"identification_status\":\"candidate\",\"collection_status\":\"partial\",\"limitations\":[\"Name is only a candidate SAS association. No configuration directory or component ownership was inferred.\"]}"
  emit("sas.components",value,"inferred","component_discovery","SAS-related runtime observation without configuration path",0)
}
AWK
  append_facts "$OUT/collection/services/components.jsonl" "$S94_PRIVATE/discovery-unlocated.jsonl"
}

discovery_runtime() {
  OBSERVED_FQDN=
  [ "$OFFLINE" = no ] || { event component_runtime_discovery not_applicable offline_files_only; return; }
  has readlink || event component_process_discovery not_available readlink_unavailable_process_paths_may_be_partial
  : > "$S94_PRIVATE/service-runtime-identities.tsv"
  run_bounded discovery_fqdn "$COMMAND_TIMEOUT" hostname -f
  if [ "$CMD_STATE" = completed ]; then OBSERVED_FQDN=$(cat "$CMD_OUT"); clean_text "$OBSERVED_FQDN" || OBSERVED_FQDN=; fi
  run_bounded discovery_processes "$COMMAND_TIMEOUT" ps -eo pid=,ppid=,user=,comm=
  if [ "$CMD_STATE" = completed ]; then
    # Examine arguments only to locate configuration. Original mode preserves
    # the selected process reads in restricted raw outputs for later analysis.
    # Prioritize SAS, Java and scheduler processes before applying the bound.
    # Keep other names eligible so custom launchers inside SAS roots survive.
    awk '$1~/^[0-9]+$/ && $2~/^[0-9]+$/ {
      row=$1 "\t" $4; name=tolower($4)
      if(name~/^(sas.*|java|objspawn|spawner|mbatchd|mbschd|sbatchd|lim|res|jfd|tkgrid|saslasr|lasr|httpd|postgres)$/) preferred[++p]=row
      else other[++o]=row
    } END {
      for(i=1;i<=p && n<4096;i++) {print preferred[i];n++}
      for(i=1;i<=o && n<4096;i++) {print other[i];n++}
    }' "$CMD_OUT" > "$S94_PRIVATE/discovery-pids"
    if [ "$(wc -l < "$CMD_OUT")" -gt 4096 ]; then event component_process_discovery partial process_limit_4096; fi
    while IFS="$TAB" read -r dp_pid dp_name; do
      dp_type=unknown dp_relevant=no dp_exe= dp_signal=
      case $dp_name in
        mbatchd|mbschd) dp_type=grid-control; dp_relevant=yes;;
        sbatchd) dp_type=grid-execution; dp_relevant=yes;;
        lim|res) dp_type=grid; dp_relevant=yes;;
        jfd) dp_type=process_manager; dp_relevant=yes; PM_OBSERVED=yes;;
        tkgrid|saslasr|lasr) dp_type=lasr; dp_relevant=yes;;
        objspawn|spawner) dp_type=object-spawner; dp_relevant=yes;;
        sas|sasexe|sasenv|SAS*) dp_relevant=yes;;
      esac
      if has readlink && [ -r "/proc/$dp_pid/exe" ]; then
        if [ "${FILE_CONTENT:-extracts}" = original ]; then
          run_bounded discovery_process_executable "$COMMAND_TIMEOUT" readlink "/proc/$dp_pid/exe"
          [ "$CMD_STATE" != completed ] || dp_exe=$(cat "$CMD_OUT")
        else dp_exe=$(readlink "/proc/$dp_pid/exe" 2>/dev/null) || dp_exe=; fi
      fi
      if [ "$dp_type" = process_manager ]; then discovery_process_manager "$dp_exe"; fi
      if [ -n "$dp_exe" ] && absolute_safe "$dp_exe" && discovery_path_in_roots "$dp_exe"; then dp_relevant=yes; dp_signal=$dp_exe; fi
      if [ "$dp_type" = process_manager ] && [ -n "${PM_ROOT:-}" ]; then dp_signal=$PM_ROOT; fi
      # Java/custom wrappers count only if an observed configured path belongs to SAS roots.
      if [ "$dp_relevant" = yes ] || [ "$dp_name" = java ]; then
        : > "$S94_PRIVATE/discovery-process-paths"
        dp_identity_before=
        [ "$dp_name" != java ] || dp_identity_before=$(discovery_process_fingerprint "$dp_pid" /proc)
        if [ -r "/proc/$dp_pid/cmdline" ]; then
          if [ "${FILE_CONTENT:-extracts}" = original ]; then
            run_bounded discovery_process_arguments "$COMMAND_TIMEOUT" cat "/proc/$dp_pid/cmdline"
            # The complete stdout is already indexed. Limit only the private
            # path-discovery input, preserving the existing 64 KiB control cap.
            dd if="$CMD_OUT" of="$S94_PRIVATE/discovery-argv" bs=1024 count=64 2>/dev/null
          else dd if="/proc/$dp_pid/cmdline" of="$S94_PRIVATE/discovery-argv" bs=1024 count=64 2>/dev/null; fi
          if [ "$(bytes "$S94_PRIVATE/discovery-argv")" -ge 65536 ]; then event component_process_discovery partial argument_path_scan_limit_64KiB "pid=$dp_pid"; fi
          tr '\000' '\n' < "$S94_PRIVATE/discovery-argv" | awk '
            prev=="-config" && /^\// {print "config\t" $0}
            /^-Dcatalina[.]base=\// {p=$0;sub(/^[^=]*=/,"",p);print "directory\t" p}
            {prev=tolower($0)}
          ' > "$S94_PRIVATE/discovery-process-paths"
        fi
        # Read the effective identity around the selected configuration fields.
        # A reused PID, changing UID or incomplete read must not qualify an
        # account. Neither arbitrary arguments nor /proc contents are exported.
        dp_effective=
        dp_identity_after=
        if [ "$dp_name" = java ] && awk -F '\t' '$1=="directory" {found=1} END {exit !found}' "$S94_PRIVATE/discovery-process-paths"; then
          run_bounded discovery_process_identity "$COMMAND_TIMEOUT" ps -p "$dp_pid" -o euid=,euser:128=
          [ "$CMD_STATE" != completed ] || dp_effective=$(cat "$CMD_OUT")
          dp_identity_after=$(discovery_process_fingerprint "$dp_pid" /proc)
        fi
        while IFS="$TAB" read -r dp_kind dp_path; do
          absolute_safe "$dp_path" || continue
          if [ "$dp_relevant" = yes ] || discovery_path_in_roots "$dp_path"; then
            dp_relevant=yes; dp_signal=$dp_path; dp_root=$dp_path
            [ "$dp_kind" != config ] || dp_root=${dp_path%/*}
            discovery_add_root config "$dp_root"
            discovery_signal "$dp_path" "$dp_type" process "pid=$dp_pid;name=$dp_name" 'ps and selected /proc path fields' "/proc/$dp_pid/cmdline:$dp_kind"
            discovery_process_identity "$dp_pid" "$dp_identity_before" "$dp_identity_after" "$dp_effective" "$dp_kind" "$dp_path" "$dp_name" >> "$S94_PRIVATE/service-runtime-identities.tsv"
          fi
        done < "$S94_PRIVATE/discovery-process-paths"
      fi
      if [ "$dp_relevant" = yes ]; then
        if [ -z "$dp_signal" ] && [ -n "$dp_exe" ] && absolute_safe "$dp_exe"; then
          dp_signal=$dp_exe; discovery_add_root additional "${dp_exe%/*}"
        fi
        if [ -z "$dp_signal" ]; then
          case $dp_type in
            grid*) dp_signal=${GRID_ROOT:-${LSF_ENVDIR:-${LSF_CONFDIR:-}}};;
            process_manager) dp_signal=${PM_ROOT:-};;
          esac
        fi
        if [ -n "$dp_signal" ]; then discovery_signal "$dp_signal" "$dp_type" process "pid=$dp_pid;name=$dp_name" 'ps -eo pid,ppid,user,comm and readlink /proc/PID/exe' "pid=$dp_pid"
        else
          event component_process_discovery partial relevant_process_without_readable_path "pid=$dp_pid;name=$dp_name"
          discovery_unlocated process "$dp_name" "$dp_pid" observed
        fi
      fi
    done < "$S94_PRIVATE/discovery-pids"
  fi
  discovery_runtime_account_facts
  : > "$S94_PRIVATE/discovery-units"
  run_bounded discovery_service_units "$COMMAND_TIMEOUT" systemctl list-unit-files --type=service --no-pager --no-legend
  [ "$CMD_STATE" != completed ] || awk '$1~/^[A-Za-z0-9_.@:-]+[.]service$/ {print $1}' "$CMD_OUT" >> "$S94_PRIVATE/discovery-units"
  run_bounded discovery_loaded_units "$COMMAND_TIMEOUT" systemctl list-units --all --type=service --no-pager --no-legend --plain
  [ "$CMD_STATE" != completed ] || awk '$1~/^[A-Za-z0-9_.@:-]+[.]service$/ {print $1}' "$CMD_OUT" >> "$S94_PRIVATE/discovery-units"
  # An uninstantiated @.service file is a template, not a unit to inspect.
  # Select all available units in bounded batches instead of cutting at 256.
  sort -u "$S94_PRIVATE/discovery-units" | awk '$0!~/@[.]service$/' > "$S94_PRIVATE/discovery-unit-selection"
  if [ "$(wc -l < "$S94_PRIVATE/discovery-unit-selection")" -gt 4096 ]; then
    event component_service_discovery partial service_limit_4096
  fi
  : > "$S94_PRIVATE/discovery-service-results"
  set --
  ds_n=0
  while IFS= read -r ds_unit; do
    ds_n=$((ds_n+1)); [ "$ds_n" -le 4096 ] || break
    set -- "$@" "$ds_unit"
    if [ "$#" -eq 16 ]; then discovery_service_batch "$@"; set --; fi
  done < "$S94_PRIVATE/discovery-unit-selection"
  [ "$#" -eq 0 ] || discovery_service_batch "$@"
  awk '
    function flush() {if(id!="") print id "\t" (exe!=""?exe:"-") "\t" (work!=""?work:"-") "\t" (state!=""?state:"unknown");id=exe=work=state=""}
    /^Id=/ {if(id!="")flush();id=substr($0,4)}
    /^ExecStart=/ {v=$0;if(v~/path=/){sub(/^.*path=/,"",v);sub(/;.*/,"",v);gsub(/^[ \t]+|[ \t]+$/,"",v);exe=v}}
    /^WorkingDirectory=/ {work=substr($0,18)}
    /^ActiveState=/ {state=substr($0,13)}
    /^$/ {flush()}
    END {flush()}
  ' "$S94_PRIVATE/discovery-service-results" > "$S94_PRIVATE/discovery-service-paths"
  while IFS="$TAB" read -r ds_unit ds_exe ds_work ds_state; do
    ds_known=no ds_linked=no
    case $ds_unit in *sas*|*SAS*|*lsf*|*lasr*|*vaar*|*jfd*|*processmanager*) ds_known=yes;; esac
    for ds_path in "$ds_work" "$ds_exe"; do
      [ "$ds_path" != - ] && [ "$ds_path" != / ] && absolute_safe "$ds_path" || continue
      if [ "$ds_known" = yes ] || discovery_path_in_roots "$ds_path"; then
        ds_root=$ds_path; [ ! -f "$ds_path" ] || ds_root=${ds_path%/*}
        discovery_add_root additional "$ds_root"
        discovery_signal "$ds_path" unknown service "unit=$ds_unit;state=$ds_state" "systemctl show $ds_unit selected_properties" executable_or_working_directory
        ds_linked=yes
      fi
    done
    if [ "$ds_known" = yes ] && [ "$ds_linked" = no ]; then
      event component_service_discovery partial relevant_service_without_readable_path "$ds_unit"
      discovery_unlocated service "$ds_unit" "$ds_unit" "$ds_state"
    fi
  done < "$S94_PRIVATE/discovery-service-paths"
}

discovery_process_fingerprint() {
  # Linux stat field 22 is starttime; status Uid's second value is effective.
  # The optional proc root is an internal test seam, not a Collector option.
  case $1 in ''|*[!0-9]*) return;; esac
  [ -r "$2/$1/stat" ] && [ -r "$2/$1/status" ] || return
  awk '
    FNR==NR {line=$0;sub(/^.*\) /,"",line);n=split(line,a," ");if(n>=20 && a[20]~/^[0-9]+$/)ticks=a[20];next}
    /^Uid:/ && $3~/^[0-9]+$/ {uid=$3}
    END {if(ticks!="" && uid!="")print ticks " " uid}
  ' "$2/$1/stat" "$2/$1/status" 2>/dev/null
}

discovery_process_identity() {
  [ -n "$2" ] && [ "$2" = "$3" ] || return 0
  # All exported values are bounded scalars. Only the Java catalina.base
  # binding has an exact service attribution rule; existing -config discovery
  # remains separate and does not add unconsumed account observations.
  S94_PID=$1 S94_FP=$2 S94_ACCOUNT=$4 S94_BINDING=$5 S94_PATH=$6 S94_PROCESS=$7 \
    awk -f "$JSON_AWK" -f - <<'AWK'
BEGIN {
  split(ENVIRON["S94_FP"],fp," ")
  # ps pads its fields; strip padding before splitting.
  value=ENVIRON["S94_ACCOUNT"];gsub(/^[[:space:]]+|[[:space:]]+$/,"",value);n=split(value,account,/[[:space:]]+/)
  kind=ENVIRON["S94_BINDING"];path=ENVIRON["S94_PATH"];name=ENVIRON["S94_PROCESS"]
  if(n!=2 || account[1]!=fp[2] || account[2]!~/^[A-Za-z0-9_][A-Za-z0-9_.@\\$-]*$/ || length(account[2])>128 ||
     ENVIRON["S94_PID"]!~/^[0-9]+$/ || fp[1]!~/^[0-9]+$/ || fp[2]!~/^[0-9]+$/ ||
     kind!="directory" || name!="java" || path!~/^\// || path~/[\t\r\n]/ ||
     !safe(path) || !safe(account[2]))exit
  print ENVIRON["S94_PID"] "\t" fp[1] "\t" fp[2] "\t" account[2] "\t" kind "\t" path "\t" name
}
AWK
}

discovery_runtime_account_facts() {
  [ -s "$S94_PRIVATE/service-runtime-identities.tsv" ] || return
  mkdir -p "$OUT/collection/services"
  sort -u "$S94_PRIVATE/service-runtime-identities.tsv" > "$OUT/collection/services/process-identities.tsv"
  hash_file "$OUT/collection/services/process-identities.tsv" || return
  [ -n "$HASH" ] || return
  S94_SOURCE=collection/services/process-identities.tsv S94_SOURCE_KIND=file S94_SOURCE_SHA=$HASH S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    awk -F '\t' -f "$JSON_AWK" -f - "$OUT/collection/services/process-identities.tsv" > "$S94_PRIVATE/service-runtime-identities.jsonl" <<'AWK'
NF==7 {
  value="{\"pid\":" $1 ",\"start_ticks\":" jquote($2) ",\"effective_uid\":" $3 ",\"effective_user\":" s94_string($4) ",\"binding_kind\":" jquote($5) ",\"binding_path\":" s94_string($6) ",\"process_name\":" s94_string($7) ",\"identity_stable\":true,\"observation_basis\":\"selected_proc_fields_and_ps_effective_identity\"}"
  emit("sas.service.runtime_identity",value,"confirmed","live_process_identity","Same PID/start ticks/effective UID before and after selected argument fields; sanitized observation",FNR)
}
AWK
  append_facts "$OUT/collection/services/facts.jsonl" "$S94_PRIVATE/service-runtime-identities.jsonl"
}

discovery_service_batch() {
  run_bounded discovery_service_properties "$COMMAND_TIMEOUT" systemctl show "$@" --no-pager --property=Id,ExecStart,WorkingDirectory,FragmentPath,ActiveState
  if [ "$CMD_STATE" = completed ]; then
    cat "$CMD_OUT" >> "$S94_PRIVATE/discovery-service-results"
    printf '\n' >> "$S94_PRIVATE/discovery-service-results"
    return
  fi
  # One unit can disappear after enumeration. Retry individually so the other
  # units are still discovered, retaining every command and failed stream.
  for ds_retry_unit do
    run_bounded discovery_service_properties "$COMMAND_TIMEOUT" systemctl show "$ds_retry_unit" --no-pager --property=Id,ExecStart,WorkingDirectory,FragmentPath,ActiveState
    if [ "$CMD_STATE" = completed ]; then
      cat "$CMD_OUT" >> "$S94_PRIVATE/discovery-service-results"
      printf '\n' >> "$S94_PRIVATE/discovery-service-results"
    fi
  done
}

discovery_process_manager() {
  pm_executable=${1:-}
  pm_parent=
  [ -z "${GRID_ROOT:-}" ] || pm_parent=$(dirname "$(dirname "$GRID_ROOT")")
  for pm_candidate in "${PM_ROOT:-}" "${JS_ENVDIR:-}" "${JS_TOP:+$JS_TOP/conf}" "${pm_parent:+$pm_parent/pm/conf}"; do
    [ -n "$pm_candidate" ] || continue
    if readable_file "$pm_candidate/js.conf"; then
      [ -n "${PM_ROOT:-}" ] || PM_ROOT=$pm_candidate
      discovery_add_root grid "$pm_candidate"
    fi
  done
  if [ -n "$pm_executable" ] && absolute_path "$pm_executable"; then
    pm_directory=${pm_executable%/*}
    pm_level=0
    while [ "$pm_directory" != / ] && [ "$pm_level" -lt 5 ]; do
      if [ -z "${PM_BIN:-}" ] && readable_executable "$pm_directory/bin/jadmin"; then PM_BIN=$pm_directory/bin; fi
      if readable_file "$pm_directory/conf/js.conf"; then
        [ -n "${PM_ROOT:-}" ] || PM_ROOT=$pm_directory/conf
        discovery_add_root grid "$pm_directory/conf"
        discovery_signal "$pm_directory/conf/js.conf" process_manager process jfd 'Observed jfd executable and configuration' "$pm_executable"
        if readable_executable "$pm_directory/bin/jadmin"; then PM_BIN=$pm_directory/bin; fi
        break
      fi
      pm_directory=${pm_directory%/*}; [ -n "$pm_directory" ] || pm_directory=/
      pm_level=$((pm_level+1))
    done
  fi
  if [ -n "${PM_ROOT:-}" ]; then
    readable_file "$PM_ROOT/js.conf" || event process_manager partial js_conf_missing_or_unreadable "$PM_ROOT"
    discovery_add_root grid "$PM_ROOT"
    pm_base=${PM_ROOT%/*}
    if [ -z "${PM_BIN:-}" ] && readable_executable "$pm_base/bin/jadmin"; then PM_BIN=$pm_base/bin; fi
  fi

}

discovery_lookup_file() {
  dl_kind=$1 dl_relative=$2
  DL_MODE= DL_RULE= DL_ROLES=
  # The trusted catalog is immutable for this discovery operation. Select its
  # kind once, preserving rule order, instead of rereading unrelated rules for
  # every candidate. Standalone callers retain the full-catalog fallback.
  dl_catalog=$CATALOG
  case $dl_kind in config|sas_home|depot|grid|logs|additional)
    if [ -n "${DISCOVERY_CATALOG_DIRECTORY:-}" ]; then
      dl_catalog=$DISCOVERY_CATALOG_DIRECTORY/$dl_kind
    fi;;
  esac
  while IFS="$TAB" read -r dl_id dl_roles dl_root dl_pattern dl_mode dl_need dl_sensitive dl_purpose; do
    case $dl_id in ''|'#'*|id) continue;; esac
    [ "$dl_root" = "$dl_kind" ] || continue
    case $dl_relative in $dl_pattern)
      printf '%s\n' "$dl_id" >> "$S94_PRIVATE/matched"
      if [ -z "$DL_MODE" ] || { [ "$DL_MODE" = inventory ] && [ "$dl_mode" != inventory ]; }; then DL_MODE=$dl_mode; DL_RULE=$dl_id; DL_ROLES=$dl_roles; fi;;
    esac
  done < "$dl_catalog"
}

discovery_lower_path() {
  # A path is classified several times before the next entry. Reuse only this
  # immutable string conversion; filesystem safety/readability is still checked.
  if [ "${DISCOVERY_LOWER_INPUT+x}" != x ] || [ "$DISCOVERY_LOWER_INPUT" != "$1" ]; then
    DISCOVERY_LOWER_INPUT=$1
    DISCOVERY_LOWER_VALUE=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')
  fi
}

retained_configuration() {
  # Test directory components, not substrings in active product names.
  # Native vaults, Metadata snapshots and WARs have their own lifecycle rules.
  rc_path=$1
  case ${rc_path##*/} in
    connectspawner_usermods.sh|startup.prerequisites|lsf_daemons) ;;
    *)
      # Remove only the active boundary. Still check both sides for copies.
      case $rc_path in
        */backup/backupserver.ini|*/backup/dropzone/*.xml|*/backup/vault/*|*/web/backup/activemq.*/examples/*)
          rc_path=${rc_path%%/backup/*}/${rc_path#*/backup/};;
        */metadataserver/backups/*)
          rc_path=${rc_path%%/metadataserver/backups/*}/${rc_path#*/metadataserver/backups/};;
        *service/backup/sasv9.cfg)
          # A live service context may be called Backup.
          [ -f "${2%/*/*}/sasv9.cfg" ] || rc_path=${rc_path%/backup/*};;
        */backup/*.xml)
          # Keep direct deployment backup policies and status files.
          case ${rc_path%/*} in */backup)
            case ${rc_path##*/} in *backup*.xml|*policy*.xml|*status*.xml) rc_path=${rc_path%/backup/*};; esac;;
          esac;;
      esac;;
  esac
  case $rc_path in
    */original/*|*/originals/*|*/backup/*|*/backups/*|*/old/*|*/archive/*|*/archives/*|*/history/*|*/historical/*|*/bak/*|*/orig/*|\
    *.bak/*|*.old/*|*.orig/*|*.original/*|*/backup[._-]*/*|*/original[._-]*/*|*/archive[._-]*/*|*/history[._-]*/*|*/old[._-]*/*|\
    */sasenvironmentmanager/agent-backup_[0-9]*/*|*/sasenvironmentmanager/server-backup_[0-9]*/*) return 0;;
    *.backup/*)
      rc_parent=${rc_path%.backup/*}
      case ${rc_parent##*/} in lev[0-9]*) return 0;; esac
      case ${1##*/} in *usermods.*|startup.prerequisites|lsf_daemons) return 0;; esac;;
  esac
  return 1
}

report_file_allowed() {
  # Shared by discovery and process_file: operational log contents, dependency
  # payloads and credential stores do not supply report configuration. Trusted
  # SAS query outputs have their own reader and do not pass through this guard.
  case ${2:-} in wizard_paths) return 0;; log|certificate) return 1;; esac
  discovery_lower_path "$1"
  rf_lower=$DISCOVERY_LOWER_VALUE
  rf_base=${rf_lower##*/}
  case $rf_base in
    *.log|*.log.*|*.out|*.out.*|*_log|*_log.*)
      # Inventory is metadata only in both content modes. Never let a legacy
      # log parser or original-copy selection read operational contents.
      [ "${2:-}" = inventory ]; return;;
    *.jar|*.class|*.so|*.so.*|*.dll|*.a|*.o|\
    *.crt|*.cer|*.pem|*.der|*.key|*.jks|*.p12|*.pfx|*.kdb|*.stash|\
    credentials*.properties|credentials.xml|password*.properties|passwd|shadow|gshadow|.netrc|.pgpass|\
    *.keytab|*.keystore|*.jceks|*.pkcs12|gfsecurity.properties|tomcat-users.xml|metaparms.sas|\
    adminusers.txt|trustedusers.txt) return 1;;
  esac
  case $rf_lower in
    */activemq/conf/users.properties|*/activemq/conf/groups.properties) return 1;;
  esac
  # The name prefilter admits the Backup XML family for catalog lookup.
  # Only policy/status files pass the subsequent content checks.
  case $rf_lower in
    */backup/*.xml) [ "${3:-}" = candidate ] && return 0;;
    */old/install.properties)
      # Allow metadata only, including in the native SASHome inventory.
      case ${3:-} in candidate|discovery|lifecycle_historical_candidate) return 0;; esac;;
  esac
  retained_configuration "$rf_lower" "$1" && return 1
  return 0
}

discovery_report_candidate() {
  # Test names before scanning the catalog or charging the file-entry budget.
  # Keep configuration under lib directories: only dependency files are excluded.
  # First use only the shell: every accepted name below must already belong to
  # one of these families. This also avoids a tr process for distribution .py,
  # .groovy, help, data and other files that cannot become report inputs.
  case ${1##*/} in
    *.[cC][fF][gG]|*.[cC][oO][nN][fF]|*.[xX][mM][lL]|*.[pP][rR][oO][pP][eE][rR][tT][iI][eE][sS]|\
    *.[rR][eE][sS][pP][oO][nN][sS][eE]|*.[rR][eE][sS][pP][oO][nN][sS][eE][fF][iI][lL][eE]|\
    *.[sS][iI][dD]|*.[tT][xX][tT]|*.[sS][hH]|*.[wW][aA][rR]|[bB][aA][cC][kK][uU][pP][sS][eE][rR][vV][eE][rR].[iI][nN][iI]|\
    *[aA][uU][tT][oO][eE][xX][eE][cC]*.[sS][aA][sS]|\
    [sS][aA][sS]|[sS][aA][sS][eE][nN][vV]*|[sS][aA][sS].[sS][eE][rR][vV][eE][rR][sS]*|\
    [lL][sS][fF].*|[lL][sS][bB].*|[mM][eE][tT][aA][dD][aA][tT][aA][jJ][oO][uU][rR][nN][aA][lL].[dD][aA][tT]|\
    startup.prerequisites|lsf_daemons|[aA][cC][tT][iI][vV][eE][mM][qQ]|[hH][tT][tT][pP][dD][cC][tT][lL]|\
    *.[lL][oO][gG]|*.[lL][oO][gG].*|*.[oO][uU][tT]|*.[oO][uU][tT].*|*_[lL][oO][gG]|*_[lL][oO][gG].*) ;;
    *) return 1;;
  esac
  if [ "${dscan_candidate_kind:-${dscan_kind:-}}" = sas_home ]; then
    # SASHome's authoritative XML/properties sources have distinctive names.
    # Product distribution metadata has thousands of other XML/resource files;
    # these already fail catalog/fallback selection below. Reject their names
    # before path conversion, safety ancestor checks and catalog rereads. Runtime
    # configuration/process roots retain their generic XML/properties support.
    case ${1##*/} in
      [rR][eE][gG][iI][sS][tT][rR][yY].[xX][mM][lL]|[pP][lL][aA][nN].[xX][mM][lL]|\
      [lL][oO][gG][cC][oO][nN][fF][iI][gG]*.[xX][mM][lL]|[lL][oO][gG]4[jJ]*.[xX][mM][lL]|\
      [iI][nN][sS][tT][aA][lL][lL].[pP][rR][oO][pP][eE][rR][tT][iI][eE][sS]) ;;
      *.[xX][mM][lL]|*.[pP][rR][oO][pP][eE][rR][tT][iI][eE][sS]) return 1;;
    esac
  fi
  case ${dscan_candidate_kind:-${dscan_kind:-}} in config|additional|logs|grid)
    case ${1##*/} in
      *.[lL][oO][gG]|*.[lL][oO][gG].*|*.[oO][uU][tT]|*.[oO][uU][tT].*|*_[lL][oO][gG]|*_[lL][oO][gG].*)
        discovery_lower_path "$1"; rf_lower=$DISCOVERY_LOWER_VALUE; rf_base=${rf_lower##*/}
        return 0;;
    esac;;
  esac
  report_file_allowed "$1" '' candidate || return 1
  case $rf_base in
    *.cfg|*.conf|*.xml|*.properties|*.response|*.responsefile|*.sid|*sas94_*.txt|\
    *deploymentregistry.txt|sas.servers|sas.servers.pre|sas.servers.mid|\
    *autoexec*.sas|*.sh|sasenv*|\
    startup.prerequisites|lsf_daemons|lsf.shared|lsf.cluster.*|lsb.queues|lsb.hosts|lsb.params|metadatajournal.dat|backupserver.ini) return 0;;
  esac
  # Only the depot catalog admits arbitrary SID text below sid_files. Let that
  # catalog decide after name eligibility, including overlapping root views.
  case $rf_lower in */sid_files/*.txt) return 0;; esac
  # Retain application/archive boundaries, not their binary contents.
  case $rf_lower in
    */sasfoundation/9.4/sas|*/sas_webapps/*.war|*/webserver/conf/sas/*.txt|\
    */web/common/webserver/*.txt|*/activemq/bin/activemq|*/webserver/bin/httpdctl) return 0;;
  esac
  return 1
}

discovery_postgresql_payload() {
  # PostgreSQL table/WAL directories are not report sources. Require the
  # adjacent PG_VERSION marker; a generic folder called data/base is not enough.
  # Inspect only names/presence, never table files or PG_VERSION contents.
  dpp_path=$1
  while [ -n "$dpp_path" ] && [ "$dpp_path" != / ]; do
    dpp_base=${dpp_path##*/}; dpp_parent=${dpp_path%/*}
    case $dpp_base in
      base|global|pg_xlog|pg_wal|pg_tblspc|pg_clog|pg_multixact|pg_subtrans|pg_twophase|\
      pg_stat|pg_stat_tmp|pg_snapshots|pg_replslot|pg_serial|pg_notify|pg_logical|pg_dynshmem|pg_commit_ts)
        readable_file "$dpp_parent/PG_VERSION" && return 0;;
    esac
    dpp_path=$dpp_parent
  done
  return 1
}

discovery_boundary_validator_prepare() {
  cat > "$S94_PRIVATE/discovery-boundary-validate.awk" <<'AWK'
function attribute(tag, name, p,q,s,v) {
  p="(^|[ \t\r\n])" name "[ \t\r\n]*=[ \t\r\n]*"
  if(!match(tag,p))return ""
  s=substr(tag,RSTART+RLENGTH);q=substr(s,1,1)
  if(q!="\"" && q!="\047")return ""
  s=substr(s,2);p=index(s,q);if(!p)return ""
  return substr(s,1,p-1)
}
function uncomment(s, a,b,padding) {
  while((a=index(s,"<!--"))>0){b=index(substr(s,a+4),"-->");if(!b)return "";padding=substr(s,a,b+6);gsub(/[^\n]/," ",padding);s=substr(s,1,a-1) padding substr(s,a+4+b+2)}
  return s
}
function source_line(s,position, prefix){prefix=substr(s,1,position-1);return gsub(/\n/,"\n",prefix)+1}
{text=text $0 "\n";lines[NR]=$0;s=$0;gsub(/[\t\r]/,"",s);if(s~/[[:cntrl:]]/)bad=1}
END {
  if(bad)exit 1
  kind=ENVIRON["S94_BOUNDARY_KIND"];expected=ENVIRON["S94_BOUNDARY_EXPECTED"]
  if(kind=="buildinfo") {
    for(i=1;i<=NR;i++){s=lines[i];sub(/\r$/,"",s);if(s=="" || s~/^#/)continue
      p=index(s,"=");if(!p)exit 1;k=substr(s,1,p-1)
      if(k!="serviceId" && k!~/^buildInfo[.](version|timeStamp|branch|commitId|commitTimeStamp)$/)exit 1
      if(seen[k]++)exit 1
      if(k=="serviceId"){if(substr(s,p+1)!=expected)exit 1;proof=i}
    }
  } else if(kind=="themes") {
    for(i=1;i<=NR;i++){s=lines[i];sub(/\r$/,"",s);if(s=="")continue
      if(s!~/^themeContent\/[A-Za-z0-9_.-]+\/(sap|sas)\/[A-Za-z0-9_./-]+$/ || s~/(^|\/)\.\.(\/|$)/)exit 1
      if(s~/\/sap\/ui\// || s~/\/sas\/hc\//)proof=i
    }
  } else if(kind=="studio_profile") {
    for(i=1;i<=NR;i++) {
      s=lines[i];gsub(/^[ \t]+|[ \t\r]+$/,"",s)
      if(s=="var profile = {")header++
      if(s=="layerOptimize: \047shrinksafe\047,")optimizer++
      if(s=="packages:[")packages++
      if(s=="name: \"" expected "\",") {
        count++;nextline=lines[i+1];gsub(/^[ \t]+|[ \t\r]+$/,"",nextline)
        if(expected~/^(dojo|dijit|dojox|dgrid|put-selector|xstyle|doh)$/) {
          destination=lines[i+2];gsub(/^[ \t]+|[ \t\r]+$/,"",destination)
          suffix=expected=="doh" ? "util/doh" : expected
          pattern="^location: \"[.][.]/dojo/dojo[0-9.]+/" suffix "\",$"
          if(nextline!~pattern || destination!="destLocation: \"dojo/" suffix "\",")exit 1
        } else if(nextline!="location: \"./content1/resources/js/" expected "\",")exit 1
        proof=i
      }
    }
    if(header!=1 || optimizer!=1 || packages!=1 || count!=1)exit 1
  } else if(kind=="studio_tests") {
    if(text!~/["\047]doh\/runner["\047]/ || text!~/doh[.]register(Tests|Url)[ \t]*\(/)exit 1
    for(i=1;i<=NR;i++)if(index(lines[i],"test/com/sas/dm/common/" expected "/")){proof=i;break}
  } else if(kind=="product") {
    clean=uncomment(text)
    if(!match(clean,/<prodPkg[ \t\r\n][^>]*>/))exit 1
    start=RSTART;tag=substr(clean,start,RLENGTH);code=attribute(tag,"software_code")
    if(code!~/^[A-Za-z0-9_]+$/ || index(expected,code "_")!=1 || attribute(tag,"lang")!=ENVIRON["S94_BOUNDARY_LOCALE"])exit 1
    proof=source_line(clean,start)
  } else if(kind=="installer") {
    clean=uncomment(text)
    if(!match(clean,/<project[ \t\r\n][^>]*>/) || attribute(substr(clean,RSTART,RLENGTH),"mode")!="uninstall")exit 1
    s=clean;offset=0
    while(match(s,/<extract[ \t\r\n][^>]*>/)){start=RSTART;span=RLENGTH;tag=substr(s,start,span)
      if(attribute(tag,"home")=="${ProductHome}" && attribute(tag,"filename")~/^[A-Za-z0-9_.-]+[.]xml$/){proof=source_line(clean,offset+start);break}
      offset+=start+span-1;s=substr(s,start+span)}
  } else if(kind=="gate_source") {
    for(i=1;i<=NR;i++)if(lines[i]~/^[ \t]*package[ \t]+com[.]sas[.]gate[ \t;]*$/){proof=i;count++}
    if(count!=1 || text!~/class[ \t]+CodeAccessor([^A-Za-z0-9_]|$)/)exit 1
  } else if(kind=="gate_controller") {
    clean=uncomment(text);s=clean;offset=0
    while(match(s,/<taskdef[ \t\r\n][^>]*>/)){start=RSTART;span=RLENGTH;tag=substr(s,start,span)
      if(attribute(tag,"classname")=="org.codehaus.groovy.ant.Groovy"){proof=source_line(clean,offset+start);break}
      offset+=start+span-1;s=substr(s,start+span)}
    if(clean!~/<groovy([ \t\r\n>])/)exit 1
  } else exit 1
  if(!proof)exit 1
  print proof
}
AWK
}

discovery_boundary_input() {
  db_input=$1 db_kind=$2 db_expected=$3 db_token=$4
  readable_file "$db_input" && file_size "$db_input" && [ "$FSIZE" -le 65536 ] || return 1
  db_bytes=$FSIZE
  db_total_bytes=$((db_total_bytes+2*db_bytes))
  if [ "$db_total_bytes" -gt 4194304 ]; then
    event component_discovery partial reference_boundary_proof_byte_limit "$db_home"; db_stop=yes; return 1
  fi
  discovery_check_time || { db_stop=yes; return 1; }
  # Reuse the existing bounded snapshot/hash record. Raw proof content never
  # enters a delivery. Compare a second bounded read before accepting the first
  # snapshot; hashing a growing original directly would have no byte limit.
  discovery_controller_reference "$db_input" "$db_token" || return 1
  [ -n "$dc_hash" ] || return 1
  db_hash=$dc_hash
  discovery_check_time || { db_stop=yes; return 1; }
  file_size "$db_input" && [ "$FSIZE" = "$db_bytes" ] || return 1
  dd if="$db_input" of="$S94_PRIVATE/discovery-boundary-second-snapshot" bs=1024 count=65 2>/dev/null || return 1
  [ "$(bytes "$S94_PRIVATE/discovery-boundary-second-snapshot")" = "$db_bytes" ] || return 1
  hash_file "$S94_PRIVATE/discovery-boundary-second-snapshot" && [ "$HASH" = "$db_hash" ] || return 1
  case $db_kind in product|installer|gate_controller)
    [ -n "${FILES_AWK:-}" ] && readable_file "$FILES_AWK" || return 1
    # The existing XML parser rejects malformed input, entities and DTDs. Its
    # classification mode emits constant metadata only; no values are exported.
    if ! S94_SOURCE=/boundary-proof.xml S94_SOURCE_COMMAND= S94_SOURCE_SHA= S94_HOST= S94_COMPONENT_OBSERVATIONS= S94_SECRET_FILE= \
      awk -v mode=xml_classification -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/discovery-classifier-snapshot" > "$S94_PRIVATE/discovery-boundary-xml-validation"; then return 1; fi
    grep -F '"reason":"unclassified_schema_or_location"' "$S94_PRIVATE/discovery-boundary-xml-validation" >/dev/null 2>&1 || return 1;;
  esac
  if ! S94_BOUNDARY_KIND=$db_kind S94_BOUNDARY_EXPECTED=$db_expected S94_BOUNDARY_LOCALE=${db_locale:-} \
    awk -f "$S94_PRIVATE/discovery-boundary-validate.awk" "$S94_PRIVATE/discovery-classifier-snapshot" > "$S94_PRIVATE/discovery-boundary-line"; then return 1; fi
  IFS= read -r db_line < "$S94_PRIVATE/discovery-boundary-line"
  case $db_line in ''|*[!0-9]*) return 1;; esac
  discovery_check_time || { db_stop=yes; return 1; }
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$db_boundary" "$db_family" "$db_input" "$db_bytes" "$db_hash" "$db_line" >> "$S94_PRIVATE/discovery-boundary-pending-proofs"
}

discovery_boundary_candidate() {
  [ "${db_stop:-no}" = no ] || return 1
  readable_dir "$db_boundary" || return 1
  discovery_check_time || { db_stop=yes; return 1; }
  db_candidates=$((db_candidates+1))
  if [ "$db_candidates" -gt 512 ]; then
    event component_discovery partial reference_boundary_proof_candidate_limit "$db_home"; db_stop=yes; return 1
  fi
  if discovery_has_runtime_reference "$db_boundary"; then
    event component_discovery completed reference_boundary_retained_explicit_or_runtime_reference "$db_boundary"; return 1
  fi
  : > "$S94_PRIVATE/discovery-boundary-pending-proofs"
  return 0
}

discovery_boundary_version() {
  case $1 in ''|*[!0-9.]*|.*|*.|*..*) return 1;; esac
}

discovery_boundary_finish() {
  if [ "$1" = yes ]; then
    # Only parent-verified paths enter this metadata-only ledger. The native
    # finder consumes exact escaped paths and the portable policy shares it.
    printf 'reference\t%s\n' "$db_boundary" >> "$S94_PRIVATE/discovery-proven-boundaries"
    cat "$S94_PRIVATE/discovery-boundary-pending-proofs" >> "$S94_PRIVATE/discovery-boundary-proofs"
  else
    event component_discovery partial reference_boundary_proof_unavailable_or_unverified "$db_boundary"
  fi
}

discovery_prepare_installer_boundaries() {
  [ "$db_stop" = no ] || return 0
  db_product=$1
  readable_dir "$db_product/installs" || return 0
  db_product_relative=${db_product#"$db_home/"}
  for db_package in "$db_product"/installs/*; do
    [ "$db_stop" = no ] || break
    discovery_check_time || { db_stop=yes; break; }
    readable_dir "$db_package/SASHome" || continue
    for db_localized in "$db_package"/SASHome/*; do
      [ "$db_stop" = no ] || break
      db_locale=${db_localized##*/}
      case $db_locale in ''|*[!A-Za-z0-9_-]*) continue;; esac
      db_boundary=$db_localized/$db_product_relative db_family=installer_payload_mirror
      discovery_boundary_candidate || continue
      db_package_id=${db_package##*/}
      if discovery_boundary_input "$db_package/Metadata/$db_locale/product.xml" product "$db_package_id" '<prodPkg' &&
        discovery_boundary_input "$db_package/Metadata/$db_locale/install.xml" installer '' '<extract'; then discovery_boundary_finish yes
      else discovery_boundary_finish no; fi
    done
  done
}

discovery_prepare_home_boundaries() {
  [ "$dscan_kind" = sas_home ] && [ "$dscan_depth" -eq 0 ] && [ "$dscan_offset" -eq 0 ] || return 0
  grep -F -x "$dscan_root" "$S94_PRIVATE/discovery-boundary-prepared-homes" >/dev/null 2>&1 && return 0
  printf '%s\n' "$dscan_root" >> "$S94_PRIVATE/discovery-boundary-prepared-homes"
  db_home=$dscan_root db_candidates=0 db_total_bytes=0 db_stop=no
  # Enumerate one validated directory at a time. A compound glob could follow
  # a symlink before the final candidate's ancestry was checked.
  for db_base in "$db_home"/SAS* "$db_home"/AccessClients "$db_home"/InstallMisc/utilities/installqual; do
    [ "$db_stop" = no ] || break
    discovery_check_time || { db_stop=yes; break; }
    readable_dir "$db_base" || continue
    db_product_name=${db_base##*/}
    for db_version_root in "$db_base"/*; do
      [ "$db_stop" = no ] || break
      discovery_check_time || { db_stop=yes; break; }
      discovery_boundary_version "${db_version_root##*/}" && readable_dir "$db_version_root" || continue
      case $db_product_name in
        SASLineageMidTier) db_app=sas.dm.lineage db_service=graph-ltjslib;;
        SASFactoryMinerMidTier) db_app=sas.factoryminer.client db_service=graph-ltjslib;;
        SASVisualAnalyticsReportViewer) db_app=sas.visualanalyticsviewer db_service=vaviewercomponent-ltjslib;;
        SASVisualAnalyticsGraphBuilder) db_app=sas.visualanalyticsgraphbuilder db_service=graphbuilder-ltjslib;;
        *) db_app=;;
      esac
      if [ -n "$db_app" ]; then
        db_boundary=$db_version_root/Static/wars/$db_app/resources db_family=static_ui_assets
        if discovery_boundary_candidate; then
          if discovery_boundary_input "$db_boundary/buildInfo.config" buildinfo "$db_service" "serviceId=$db_service"; then discovery_boundary_finish yes
          else discovery_boundary_finish no; fi
        fi
      fi
      if [ "$db_product_name" = SASHTMLApplicationThemes ]; then
        db_boundary=$db_version_root/Static/HTMLThemeDesigner/wars/sas.htmlthemedesigner/themeContent db_family=static_theme_assets
        if discovery_boundary_candidate; then
          if discovery_boundary_input "$db_boundary/libraryList.txt" themes '' 'themeContent/'; then discovery_boundary_finish yes
          else discovery_boundary_finish no; fi
        fi
      fi
      if [ "$db_product_name" = SASStudioMidTier ]; then
        db_studio=$db_version_root/Static/wars/sas.sasstudio/resources/js
        for db_target in com studio dojo dijit dojox dgrid put-selector xstyle doh; do
          case $db_target in com|studio) db_target_path=$db_target;; doh) db_target_path=dojo/util/doh;; *) db_target_path=dojo/$db_target;; esac
          db_boundary=$db_studio/$db_target_path db_family=studio_ui_library
          if discovery_boundary_candidate; then
            if discovery_boundary_input "$db_studio/profiles/sasstudio.profile.js" studio_profile "$db_target" 'var profile = {'; then discovery_boundary_finish yes
            else discovery_boundary_finish no; fi
          fi
        done
        for db_target in components util; do
          db_boundary=$db_studio/test/com/sas/dm/common/$db_target db_family=studio_ui_tests
          if discovery_boundary_candidate; then
            if discovery_boundary_input "$db_studio/test/alltests.js" studio_tests "$db_target" 'doh/runner'; then discovery_boundary_finish yes
            else discovery_boundary_finish no; fi
          fi
        done
      fi
      if [ "$db_product_name" = AccessClients ]; then
        for db_client in "$db_version_root"/*; do
          [ "$db_stop" = no ] || break
          discovery_check_time || { db_stop=yes; break; }
          discovery_prepare_installer_boundaries "$db_client"
        done
      else discovery_prepare_installer_boundaries "$db_version_root"; fi
      if [ "$db_product_name" = SASDeploymentManager ] && readable_dir "$db_version_root/products"; then
        for db_wizard in "$db_version_root"/products/cfgwizard__*; do
          [ "$db_stop" = no ] || break
          db_boundary=$db_wizard/Utilities/contrib/gate/src db_family=deployment_generator_source
          discovery_boundary_candidate || continue
          if discovery_boundary_input "$db_boundary/com/sas/gate/CodeAccessor.groovy" gate_source '' 'package com.sas.gate' &&
            discovery_boundary_input "${db_boundary%/*}/invoketarget.xml" gate_controller '' 'org.codehaus.groovy.ant.Groovy'; then discovery_boundary_finish yes
          else discovery_boundary_finish no; fi
        done
      fi
    done
  done
}

discovery_lifecycle() {
  # Recognized distribution assets are not proof of configured services. This
  # policy never sources a path and never treats a Word/example as installation data.
  DISCOVERY_LIFECYCLE=runtime
  # Keep this classifier callable on its own by the lifecycle review harness.
  if [ "${DISCOVERY_LOWER_INPUT+x}" != x ] || [ "$DISCOVERY_LOWER_INPUT" != "$1" ]; then
    DISCOVERY_LOWER_INPUT=$1
    DISCOVERY_LOWER_VALUE=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')
  fi
  dl_lower=$DISCOVERY_LOWER_VALUE
  case $dl_lower in */static/*|*/installs/*|*/utilities/contrib/gate/src|*/utilities/contrib/gate/src/*)
    if [ -n "${S94_PRIVATE:-}" ] && [ -s "$S94_PRIVATE/discovery-proven-boundaries" ] &&
      S94_BOUNDARY_PATH=$1 awk -F '\t' '$1=="reference" && (ENVIRON["S94_BOUNDARY_PATH"]==$2 || index(ENVIRON["S94_BOUNDARY_PATH"],$2 "/")==1){found=1;exit} END{exit !found}' "$S94_PRIVATE/discovery-proven-boundaries"; then
      DISCOVERY_LIFECYCLE=reference; return
    fi;;
  esac
  # Boundaries require product location plus bounded content proof. API docs
  # and bundled Java sources are not runtime configuration. An explicitly
  # selected/observed runtime reference into either subtree takes precedence.
  dl_reference_root= dl_reference_file= dl_reference_marker=
  case $dl_lower in
    */web/sasenvironmentmanager/*/pdk/javadoc|*/web/sasenvironmentmanager/*/pdk/javadoc/*)
      dl_reference_suffix=${dl_lower#*/pdk/javadoc}
      dl_reference_root=$1
      while [ -n "$dl_reference_suffix" ]; do
        dl_reference_suffix=${dl_reference_suffix%/*}; dl_reference_root=${dl_reference_root%/*}
      done
      dl_reference_file=$dl_reference_root/index.html
      dl_reference_marker='Hyperic HQ Plugin API';;
    */web/activemq/examples/openwire/advanced-scenarios/jms-example-*/src|\
    */web/activemq/examples/openwire/advanced-scenarios/jms-example-*/src/*|\
    */web/backup/activemq.*/examples/openwire/advanced-scenarios/jms-example-*/src|\
    */web/backup/activemq.*/examples/openwire/advanced-scenarios/jms-example-*/src/*)
      dl_reference_relative=${dl_lower#*/examples/openwire/advanced-scenarios/}
      dl_reference_project=${dl_reference_relative%%/*}
      case $dl_reference_relative in "$dl_reference_project"/src|"$dl_reference_project"/src/*)
        dl_reference_suffix=${dl_reference_relative#"$dl_reference_project"/src}
        dl_reference_root=$1
        while [ -n "$dl_reference_suffix" ]; do
          dl_reference_suffix=${dl_reference_suffix%/*}; dl_reference_root=${dl_reference_root%/*}
        done
        dl_reference_file=${dl_reference_root%/*}/pom.xml
        dl_reference_marker='<artifactId>advanced-openwire-example</artifactId>';;
      esac;;
  esac
  if [ -n "$dl_reference_file" ] && readable_file "$dl_reference_file" &&
      file_size "$dl_reference_file" && [ "$FSIZE" -le 65536 ]; then
    if ! discovery_has_runtime_reference "$dl_reference_root" &&
        discovery_controller_reference "$dl_reference_file" "$dl_reference_marker"; then
      DISCOVERY_LIFECYCLE=reference; return
    fi
  fi
  case $dl_lower in
    */sampleplans__*|*/sasstudiobasic/*/template_unx|*/sasstudiobasic/*/template_unx/*|*/sasstudiobasic/*/template_win|*/sasstudiobasic/*/template_win/*|*/sasstudiobasic/*/template_usermods|*/sasstudiobasic/*/template_usermods/*|*/webserver/conf/original|*/webserver/conf/original/*)
      DISCOVERY_LIFECYCLE=reference; return;;
  esac
  # Deployment Manager ships configuration dialogs/defaults/translations here.
  # This is a distribution boundary, not the applied configuration or registry.
  # Require exactly one numeric version segment; generic product_data survives.
  case $dl_lower in */sasdeploymentmanager/*/product_data|*/sasdeploymentmanager/*/product_data/*)
    dl_manager_relative=${dl_lower#*/sasdeploymentmanager/}
    dl_manager_version=${dl_manager_relative%%/*}
    case $dl_manager_version in ''|*[!0-9.]*|.*|*.|*..*) ;; *)
      case $dl_manager_relative in "$dl_manager_version"/product_data|"$dl_manager_version"/product_data/*)
        DISCOVERY_LIFECYCLE=reference; return;;
      esac;;
    esac;;
  esac
  # Keep the vault's policy/history XML eligible, but never descend into a
  # timestamped backup containing configuration copies and customer payloads.
  case $dl_lower in */backup/vault/*)
    dl_vault_relative=${dl_lower#*/backup/vault/}
    dl_vault_snapshot=${dl_vault_relative%%/*}
    case $dl_vault_snapshot in [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]t[0-9][0-9]_[0-9][0-9]_[0-9][0-9])
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
    esac;;
  esac
  # Metadata Server retains timestamped repository/configuration snapshots.
  # Do not turn their ConfigurationFiles back into configured server instances.
  # Policy/history beside the snapshots remains eligible. A positively observed
  # process/service reference inside a snapshot takes precedence over its name.
  case $dl_lower in */metadataserver/backups/*)
    dl_metadata_relative=${dl_lower#*/metadataserver/backups/}
    dl_metadata_snapshot=${dl_metadata_relative%%/*}
    case $dl_metadata_snapshot in
      [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]t[0-9][0-9]_[0-9][0-9]_[0-9][0-9][+-][0-9][0-9]_[0-9][0-9]|\
      [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]t[0-9][0-9]_[0-9][0-9]_[0-9][0-9])
        dl_metadata_root=$1
        while :; do
          case $dl_metadata_relative in */*) dl_metadata_relative=${dl_metadata_relative%/*}; dl_metadata_root=${dl_metadata_root%/*};; *) break;; esac
        done
        if [ -n "${S94_PRIVATE:-}" ] && [ -f "$S94_PRIVATE/discovery-observations" ]; then
          if S94_SNAPSHOT_ROOT=$dl_metadata_root awk -F '\t' '
            $1=="link" && ($3=="process" || $3=="service") && $5=="command" &&
            ($2==ENVIRON["S94_SNAPSHOT_ROOT"] || index($2,ENVIRON["S94_SNAPSHOT_ROOT"] "/")==1) {found=1}
            END {exit !found}' "$S94_PRIVATE/discovery-observations"; then return; fi
        fi
        DISCOVERY_LIFECYCLE=historical_candidate; return;;
    esac;;
  esac
  # AppServer's generator retains timestamped src/lib siblings. Preserve a
  # lone renamed tree, and any retained name explicitly mentioned by the
  # current controller; only inventory the other recognized retained copies.
  case $dl_lower in */web/scripts/appserver/src.*|*/web/scripts/appserver/lib.*)
    dl_generator_relative=${dl_lower#*/web/scripts/appserver/}
    dl_generator_child=${dl_generator_relative%%/*}
    case $dl_generator_child in src.[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-[0-9][0-9].[0-9][0-9].[0-9][0-9]|lib.[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-[0-9][0-9].[0-9][0-9].[0-9][0-9]) ;; *) return;; esac
    dl_retained=$1
    # Ascend by the exact suffix depth, so an unrelated dated lib directory
    # below src.custom can never masquerade as a direct retained sibling.
    while :; do
      case $dl_generator_relative in */*)
        dl_generator_relative=${dl_generator_relative%/*}
        dl_retained=${dl_retained%/*};;
        *) break;;
      esac
    done
    dl_retained_name=${dl_retained##*/}
    dl_generator=${dl_retained%/*}
    if readable_dir "$dl_generator/src" && readable_file "$dl_generator/appsrvconfig.sh" &&
        file_size "$dl_generator/appsrvconfig.sh" && [ "$FSIZE" -le 65536 ]; then
      if discovery_controller_reference "$dl_generator/appsrvconfig.sh" "$dl_retained_name"; then return
      else [ "$?" -eq 1 ] || return; fi
      DISCOVERY_LIFECYCLE=historical_candidate
    fi
    return;;
  esac
  # Vendor-retained WAR copies are an inventoried historical boundary. Match
  # exactly one WebAppServer instance, not arbitrary directories named Backup
  # or a Backup directory inside a currently deployed application's WAR.
  case $dl_lower in */web/webappserver/*/sas_webapps/backup|*/web/webappserver/*/sas_webapps/backup/*)
    dl_web_relative=${dl_lower#*/web/webappserver/}
    dl_web_instance=${dl_web_relative%%/*}
    [ -n "$dl_web_instance" ] || return 0
    case $dl_web_relative in
      "$dl_web_instance"/sas_webapps/backup|"$dl_web_instance"/sas_webapps/backup/*)
        DISCOVERY_LIFECYCLE=historical_candidate; return;;
    esac;;
  esac
  # HQU localization bundles contain UI labels whose keys resemble settings
  # (Host, Services, log). Keep their inventory, not false technical facts.
  # Other HQU properties/XML and similarly named files elsewhere stay eligible.
  case $dl_lower in */hq-engine/hq-server/webapps/root/hqu/*)
    case ${dl_lower##*/} in
      *_i18n*.properties) DISCOVERY_LIFECYCLE=payload; return;;
    esac;;
  esac
  # Environment Manager's Hyperic resource bundles have the same misleading
  # setting-like label keys. Do not generalize this to other properties files.
  case $dl_lower in */hq-engine/hq-server/webapps/root/web-inf/classes/org/hyperic/hq/*)
    case ${dl_lower##*/} in
      resources.properties|resources_*.properties) DISCOVERY_LIFECYCLE=payload; return;;
    esac;;
  esac
  case ${dl_lower%/*} in */hq-engine/hq-server/webapps/root/web-inf/classes)
    case ${dl_lower##*/} in
      applicationresources.properties|applicationresources_*.properties) DISCOVERY_LIFECYCLE=payload; return;;
    esac;;
  esac
  case $dl_lower in
    */backup/results/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]t*)
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
    */webserver/conf/backup|*/webserver/conf/backup/*|*/webserver/ssl/old|*/webserver/ssl/old/*)
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
    */old/install.properties|*.original|*.bak|*.bak/*|*.old|*.old/*|*.orig|*.orig/*|*~)
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
    *.backup)
      # Product and custom directory names may legitimately end in .backup.
      # Only an existing retained file suffix supplies this historical hint.
      if [ -f "$1" ] && [ ! -d "$1" ]; then DISCOVERY_LIFECYCLE=historical_candidate; fi
      return;;
  esac
  dl_basename=${dl_lower##*/}
  case $dl_basename in *.cfg|*.sas|*.xml|*.properties|*.sh|*.conf|sasenv*)
    # Both YYYYMMDD and DDMMYYYY occur in administrator-retained copies. A
    # retained name permits metadata only, never current settings.
    case $dl_basename in *[._-][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].*|\
      *[._-][0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].*|\
      *[._-]old.*|*_old[0-9_-]*.*|*[._-]orig.*|*[._-]original.*|*[._-]bak.*|*[._-]backup.*|*[._-]history.*|*[._-]historical.*)
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
    esac;;
  esac
  case $dl_lower in
    */webappserver/*/sas_webapps/*.war/resources|*/webappserver/*/sas_webapps/*.war/resources/*|\
    */webappserver/*/sas_webapps/*.war/html|*/webappserver/*/sas_webapps/*.war/html/*|\
    */webappserver/*/sas_webapps/*.war/scripts|*/webappserver/*/sas_webapps/*.war/scripts/*|\
    */webappserver/*/sas_webapps/*.war/images|*/webappserver/*/sas_webapps/*.war/images/*|\
    */webappserver/*/sas_webapps/*.war/web-inf/lib|*/webappserver/*/sas_webapps/*.war/web-inf/lib/*|\
    */webappserver/*/temp|*/webappserver/*/temp/*|*/webappserver/*/work|*/webappserver/*/work/*|\
    */web/temp|*/web/temp/*|*/sasstudiosessions|*/sasstudiosessions/*)
      DISCOVERY_LIFECYCLE=payload;;
  esac
}

discovery_has_runtime_reference() {
  [ -n "${S94_PRIVATE:-}" ] || return 1
  dr_reference=$1
  if [ -f "$S94_PRIVATE/discovery-roots" ]; then
    while IFS="$TAB" read -r dr_refkind dr_refroot; do
      case $dr_refroot in "$dr_reference"|"$dr_reference"/*) return 0;; esac
    done < "$S94_PRIVATE/discovery-roots"
  fi
  [ -f "$S94_PRIVATE/discovery-observations" ] || return 1
  S94_REFERENCE_ROOT=$dr_reference awk -F '\t' '
    $1=="link" && ($3=="process" || $3=="service") && $5=="command" &&
    ($2==ENVIRON["S94_REFERENCE_ROOT"] || index($2,ENVIRON["S94_REFERENCE_ROOT"] "/")==1){found=1}
    END{exit !found}' "$S94_PRIVATE/discovery-observations"
}

discovery_controller_reference() {
  # Classification and its hash must use the same bounded bytes. Do not copy
  # this script into the package or execute it. Standalone classifier callers
  # without a private workspace retain conservative reference detection only.
  if [ -z "${S94_PRIVATE:-}" ]; then grep -F -q "$2" "$1"; return; fi
  dc_snapshot=$S94_PRIVATE/discovery-classifier-snapshot
  if ! dd if="$1" of="$dc_snapshot" bs=1024 count=65 2>/dev/null; then return 2; fi
  dc_size=$(bytes "$dc_snapshot")
  if [ "$dc_size" != "$FSIZE" ] || [ "$dc_size" -gt 65536 ]; then return 2; fi
  dc_hash=
  if command -v hash_file >/dev/null 2>&1; then
    hash_file "$dc_snapshot" || return 2
    dc_hash=$HASH
  fi
  printf '%s\t%s\t%s\n' "$1" "$dc_size" "$dc_hash" >> "$S94_PRIVATE/discovery-classifier-inputs"
  grep -F -q "$2" "$dc_snapshot"
}

discovery_clock() {
  if [ "${DISCOVERY_CLOCK:-wall}" = proc ]; then
    # Linux uptime is monotonic and can be read by the shell itself. Preserve
    # centiseconds across short directory visits instead of losing fractional
    # active time, and avoid spawning date for every candidate.
    IFS=' ' read -r dc_uptime dc_idle < /proc/uptime || return 1
    case $dc_uptime in *.*) ;; *) return 1;; esac
    dc_seconds=${dc_uptime%.*} dc_fraction=${dc_uptime#*.}
    case $dc_seconds:$dc_fraction in *[!0-9:]*|:*|*:) return 1;; esac
    [ "${#dc_fraction}" -eq 2 ] || return 1
    # Prefix 1 avoids octal interpretation for 08/09 in POSIX arithmetic.
    dscan_now=$((dc_seconds*100+1$dc_fraction-100))
  else
    dscan_now=$(date +%s 2>/dev/null)
    case $dscan_now in ''|*[!0-9]*) return 1;; esac
  fi
}

discovery_check_time() {
  if ! discovery_clock; then
    : > "$S94_PRIVATE/discovery-timeout-$dscan_id"
    event component_discovery partial scan_clock_unavailable "$dscan_root"
    return 1
  fi
  case $dscan_start:$dscan_now in *[!0-9:]*|:) ;; *)
    if [ $((dscan_spent+dscan_now-dscan_start)) -ge "$((SCAN_SECONDS*${DISCOVERY_CLOCK_SCALE:-1}))" ]; then
      : > "$S94_PRIVATE/discovery-timeout-$dscan_id"
      event component_discovery partial active_scan_time_limit "$dscan_root"
      return 1
    fi;;
  esac
}

discovery_directory_views() {
  # One filesystem enumeration can serve several catalog views. Relative paths
  # still use each original root. Deepest roots come first, then operator order,
  # matching breadth-first independent discovery's earliest file observations.
  if [ -f "$S94_PRIVATE/discovery-ordered-view-roots" ]; then
    : > "$S94_PRIVATE/discovery-directory-views"
    while IFS="$TAB" read -r dv_length dv_order dv_kind dv_root; do
      case "$dscan_dir/" in "$dv_root/"*)
        printf '%s\t%s\t%s\t%s\n' "$dv_length" "$dv_order" "$dv_kind" "$dv_root" >> "$S94_PRIVATE/discovery-directory-views";;
      esac
    done < "$S94_PRIVATE/discovery-ordered-view-roots"
  else
    printf '0\t1\t%s\t%s\n' "$dscan_kind" "$dscan_root" > "$S94_PRIVATE/discovery-directory-views"
  fi
  dscan_candidate_kind=$dscan_kind
  while IFS="$TAB" read -r dv_depth dv_order dv_kind dv_root; do
    case $dv_kind in config|additional|grid) dscan_candidate_kind=config;; esac
  done < "$S94_PRIVATE/discovery-directory-views"
}

discovery_operational_log_name() {
  # A log suffix or a numeric/date rotation is filename evidence. A utility
  # such as replay_instruction_log.py is source code, not a rotated log.
  # The broad report_file_allowed guard remains in place: an unclassified
  # suffix must never cause operational contents to be read as configuration.
  case $1 in
    *.log|*.out|*_log) return 0;;
    *.log.*) dlog_suffix=${1##*.log.};;
    *.out.*) dlog_suffix=${1##*.out.};;
    *_log.*) dlog_suffix=${1##*_log.};;
    *) return 1;;
  esac
  case $dlog_suffix in
    gz|bz2|xz|zst|z|zip) return 0;;
    *.gz|*.bz2|*.xz|*.zst|*.z|*.zip) dlog_suffix=${dlog_suffix%.*};;
  esac
  case $dlog_suffix in ''|*[!0-9._-]*) return 1;; esac
  case $dlog_suffix in [0-9]*) return 0;; *) return 1;; esac
}

discovery_file_views() {
  : > "$S94_PRIVATE/discovery-file-views"
  DISCOVERY_FILE_ELIGIBLE=no
  while IFS="$TAB" read -r dv_depth dv_order dv_kind dv_root; do
    discovery_lookup_file "$dv_kind" "${dscan_path#"$dv_root/"}"
    # --config-root may select the parent of one or more deployment levels.
    # Reuse the exact local-backup catalog rule beneath those levels; its
    # projection-only mode must also apply in original-content collections.
    # Existing traversal bounds and lifecycle pruning still decide eligibility.
    if [ -z "$DL_MODE" ] && [ "$dv_kind" = config ]; then
      case ${dscan_path#"$dv_root/"} in
        */Backup/BackupServer.ini) discovery_lookup_file config Backup/BackupServer.ini;;
      esac
    fi
    case $dv_kind in config|additional|logs|grid)
      if discovery_operational_log_name "$rf_base"; then
        DL_MODE=inventory DL_RULE=operational_log_inventory DL_ROLES=all
      fi;;
    esac
    report_file_allowed "$dscan_path" "$DL_MODE" discovery || continue
    if [ -z "$DL_MODE" ]; then
      case $dv_kind:$rf_base in
        config:*.cfg|config:*.conf|config:*.xml|config:*.properties|\
        additional:*.cfg|additional:*.conf|additional:*.xml|additional:*.properties|\
        grid:*.cfg|grid:*.conf|grid:*.xml|grid:*.properties) ;;
        *:sasv9*.cfg|*:sasenv*|*:logconfig*.xml|*:log4j*.xml|*:install.properties|\
        *:deploymentregistry.txt|*:registry.xml|*:plan.xml|*:*.response|*:*.responsefile|*:sas94_*.txt|\
        *:sas.servers|*:sas.servers.pre|*:sas.servers.mid|*:level_env*.sh|*:setenv.sh|*:catalina.sh|\
        *:metadataserver*.sh|*:workspaceserver*.sh|*:pooledworkspaceserver*.sh|*:storedprocessserver*.sh|\
        *:batchserver*.sh|*:sasbatch*.sh|*:objectspawner*.sh|*:connectspawner*.sh|*:connectserver*.sh|\
        *:olapserver*.sh|*:gridserver*.sh|*:schedulingserver*.sh|*:deploymenttesterserver.sh|\
        *:remoteservices.sh|*:irstudio.sh|*:webinfdsvrc*.sh|*:aacmndbsvrc*.sh|*:dcmcomdsvrc*.sh|*:tcruntime-ctl.sh|*:hq-agent.sh|*:hq-server.sh|\
        *:geode-locator.sh|*:dipjobrunner.sh|*:activemq|*:httpdctl|*:*autoexec*.sas|*:lsf_daemons|*:startup.prerequisites|*:lsf.shared|*:lsf.cluster.*|*:lsb.queues|*:lsb.hosts|*:lsb.params) ;;
        *) continue;;
      esac
    fi
    DISCOVERY_FILE_ELIGIBLE=yes
    printf '%s\t%s\t%s\t%s\t%s\n' "$dv_kind" "$dv_root" "${DL_MODE:--}" "${DL_RULE:--}" "${DL_ROLES:--}" >> "$S94_PRIVATE/discovery-file-views"
  done < "$S94_PRIVATE/discovery-directory-views"
}

discovery_native_prepare() {
  DISCOVERY_NATIVE_READY=no
  dnp_home=no
  while IFS="$TAB" read -r dnp_kind dnp_root; do
    [ "$dnp_kind" != sas_home ] || dnp_home=yes
  done < "$S94_PRIVATE/discovery-roots"
  [ "$dnp_home" = yes ] || return 0
  command -v run_bounded >/dev/null 2>&1 || return 0
  command -v find >/dev/null 2>&1 || return 0
  mkdir -m 700 "$S94_PRIVATE/discovery-find-probe" || return 0
  # Test extensions on private empty input. Non-GNU find retains the walker.
  cat > "$S94_PRIVATE/discovery-find-capability.sh" <<'SH'
#!/bin/sh
if find "$1" -maxdepth 0 -iname '*' -ipath '*' -exec /bin/sh -c 'exit 0' collector-find '{}' + >/dev/null 2>&1; then
  printf 'supported\n'
else printf 'unsupported_exit_%s\n' "$?"; fi
SH
  run_bounded discovery_find_capability 2 /bin/sh "$S94_PRIVATE/discovery-find-capability.sh" "$S94_PRIVATE/discovery-find-probe"
  [ "$CMD_STATE" = completed ] || return 0
  if [ "$(cat "$CMD_OUT")" != supported ]; then
    event component_discovery completed native_finder_unsupported_portable_fallback
    return 0
  fi
  # Only the reviewed distributed library is executable code. The finder never
  # sources a path from the installation. Freeze the policy used by callbacks.
  if ! readable_file "$DISCOVERY_LIB" || ! cp "$DISCOVERY_LIB" "$S94_PRIVATE/discovery-native-library.sh"; then
    event component_discovery partial native_policy_snapshot_unavailable; return 0
  fi
  cat > "$S94_PRIVATE/discovery-find-prune.sh" <<'SH'
#!/bin/sh
LC_ALL=C; export LC_ALL
S94_PRIVATE=$1
native_fail() { printf 'error\n' >> "$S94_PRIVATE/native-prune-errors"; exit 0; }
# The callback returns0 to prune and1 to keep. Other internal failures must not
# become find predicate false: mark them and prune closed until parent review.
. "$2" || native_fail
p=$3
TAB=$(printf '\t')
clean_text() { [ -n "$1" ] && [ "${#1}" -le 4096 ] || return 1; case $1 in *[[:cntrl:]]*) return 1;; esac; }
absolute_safe() {
  clean_text "$1" || return 1
  case $1 in /*) ;; *) return 1;; esac
  case $1 in //*|*/../*|*/..|*/./*|*/.) return 1;; esac
  ap=$1; while [ "$ap" != / ]; do [ ! -L "$ap" ] || return 1; ap=${ap%/*}; [ -n "$ap" ] || ap=/; done
}
readable_file() { absolute_safe "$1" && [ -f "$1" ] && [ -r "$1" ]; }
# Content-dependent proofs are deliberately deferred to the parent, which
# records the exact bounded snapshot hash. This callback inspects names only.
readable_dir() { return 1; }
file_size() { return 1; }
absolute_safe "$p" || exit 0
if discovery_postgresql_payload "$p"; then exit 0; fi
discovery_lifecycle "$p" || native_fail
case $DISCOVERY_LIFECYCLE in runtime) exit 1;; reference|historical_candidate|payload) exit 0;; *) native_fail;; esac
SH
  cat > "$S94_PRIVATE/discovery-find-prune-run.sh" <<'SH'
#!/bin/sh
workspace=$1; shift
/bin/sh "$workspace/discovery-find-prune.sh" "$workspace" "$@"
rc=$?
case $rc in 0|1) exit "$rc";; *) printf 'error\n' >> "$workspace/native-prune-errors"; exit 0;; esac
SH
  # Paths arrive as argv, never executable text. No discovered content is read.
  cat > "$S94_PRIVATE/discovery-find-emitter.sh" <<'SH'
#!/bin/sh
LC_ALL=C; export LC_ALL
workspace=$1; raw=$2; maxbytes=$3; shift 3
rawbytes=0
if [ "$raw" = original ]; then IFS= read -r rawbytes < "$workspace/native-raw-bytes" || exit 75; fi
for p do
  if [ "$raw" = original ]; then
    rawbytes=$((rawbytes+${#p}+1))
    if [ "$rawbytes" -le "$maxbytes" ]; then printf '%s\000' "$p" >> "$workspace/discovery-entries" || exit 75
    else : > "$workspace/native-raw-limited"; fi
    continue
  fi
  case $p in /*) ;; *) printf 'U\tunsafe_name\n'; continue;; esac
  case $p in *[[:cntrl:]]*) printf 'U\tunsafe_name\n'; continue;; esac
  [ "${#p}" -le 4096 ] || { printf 'U\tunsafe_name\n'; continue; }
  if [ -L "$p" ]; then printf 'L\t%s\n' "$p"
  elif [ -d "$p" ]; then
    if [ "$raw" = boundary ]; then printf 'B\t%s\n' "$p"; else printf 'D\t%s\n' "$p"; fi
  elif [ -f "$p" ]; then printf 'F\t%s\n' "$p"; fi
done
if [ "$raw" = original ]; then printf '%s\n' "$rawbytes" > "$workspace/native-raw-bytes" || exit 75; fi
SH
  DISCOVERY_NATIVE_READY=yes
}

discovery_native_home() {
  # A name-only native index avoids a shell/stat/catalog visit for every vendor
  # distribution directory. Explicit custom/runtime roots keep their full views.
  # Never put this narrower enumeration in the all-catalog directory cache.
  [ "${DISCOVERY_NATIVE_READY:-no}" = yes ] && [ "$dscan_kind" = sas_home ] &&
    [ "$dscan_depth" -eq 0 ] && [ "$dscan_offset" -eq 0 ] || return 1
  # Equal/ancestor views require the shared portable enumeration. Strictly
  # nested roots can own their independent portable subtrees: prune them from
  # this narrower index, before even the original-mode name inventory action.
  # This partitions physical entries without claiming recursive completion or
  # losing arbitrary XML/configuration eligible only through a nested view.
  while IFS="$TAB" read -r dn_viewkind dn_viewroot; do
    if [ "$dn_viewkind" = sas_home ] && [ "$dn_viewroot" = "$dscan_root" ]; then continue; fi
    case "$dscan_root/" in "$dn_viewroot/"*) return 1;; esac
  done < "$S94_PRIVATE/discovery-roots"
  dn_remaining=$((SCAN_SECONDS-(dscan_spent+dscan_now-dscan_start)/DISCOVERY_CLOCK_SCALE))
  [ "$dn_remaining" -gt 0 ] || { discovery_check_time; return 0; }
  printf '%s\n' "${DISCOVERY_ENTRY_BYTES:-0}" > "$S94_PRIVATE/native-raw-bytes"
  rm -f "$S94_PRIVATE/native-raw-limited"
  : > "$S94_PRIVATE/native-prune-errors"
  set -- find "$dscan_root" -maxdepth "$((MAX_DEPTH+1))"
  dn_nested_count=0
  while IFS="$TAB" read -r dn_viewkind dn_viewroot; do
    [ "$dn_viewroot" != "$dscan_root" ] || continue
    case "$dn_viewroot/" in "$dscan_root/"*)
      # -path interprets glob syntax even when its argv is shell-quoted. Escape
      # every metacharacter so one selected root cannot hide a sibling tree.
      dn_literal=$(printf '%s\n' "$dn_viewroot" | sed 's/[][\\*?]/\\&/g') || return 1
      if [ "$dn_nested_count" -eq 0 ]; then set -- "$@" '(' -path "$dn_literal"
      else set -- "$@" -o -path "$dn_literal"; fi
      dn_nested_count=$((dn_nested_count+1));;
    esac
  done < "$S94_PRIVATE/discovery-roots"
  if [ "$dn_nested_count" -gt 0 ]; then set -- "$@" ')' -prune -o '('; fi
  dn_proven_count=0
  while IFS="$TAB" read -r dn_lifecycle dn_boundary; do
    [ "$dn_lifecycle" = reference ] || continue
    case $dn_boundary in "$dscan_root"/*)
      dn_literal=$(printf '%s\n' "$dn_boundary" | sed 's/[][\\*?]/\\&/g') || return 1
      if [ "$dn_proven_count" -eq 0 ]; then set -- "$@" '(' -path "$dn_literal"
      else set -- "$@" -o -path "$dn_literal"; fi
      dn_proven_count=$((dn_proven_count+1));;
    esac
  done < "$S94_PRIVATE/discovery-proven-boundaries"
  if [ "$dn_proven_count" -gt 0 ]; then
    set -- "$@" ')' -exec /bin/sh "$S94_PRIVATE/discovery-find-emitter.sh" "$S94_PRIVATE" boundary "$MAX_FILE_BYTES" '{}' + -prune -o '('
  fi
  if [ "${FILE_CONTENT:-extracts}" = original ]; then
    # A separate action preserves the existing NUL name inventory without
    # promoting arbitrary binary files to candidates or directory context.
    set -- "$@" -exec /bin/sh "$S94_PRIVATE/discovery-find-emitter.sh" "$S94_PRIVATE" original "$MAX_FILE_BYTES" '{}' +
  fi
  # Run the shared policy only for plausible boundary names. Preserve pruning
  # before traversing Vault/Metadata snapshots, PostgreSQL data and known assets.
  set -- "$@" '(' -type d '(' -iname product_data -o -iname 'sampleplans__*' -o -iname 'template_*' \
    -o -name base -o -name global -o -name 'pg_*' -o -iname '[0-9][0-9][0-9][0-9]-*' \
    -o -iname backup -o -iname old -o -iname original -o -iname '*.bak' -o -iname '*.old' -o -iname '*.orig' -o -name '*~' \
    -o -iname sasstudiosessions -o -iname temp -o -iname work \
    -o -ipath '*/webappserver/*/sas_webapps/*.war/resources' -o -ipath '*/webappserver/*/sas_webapps/*.war/html' \
    -o -ipath '*/webappserver/*/sas_webapps/*.war/scripts' -o -ipath '*/webappserver/*/sas_webapps/*.war/images' \
    -o -ipath '*/webappserver/*/sas_webapps/*.war/web-inf/lib' ')' \
    -exec /bin/sh "$S94_PRIVATE/discovery-find-prune-run.sh" "$S94_PRIVATE" "$S94_PRIVATE/discovery-native-library.sh" '{}' ';' \
    -exec /bin/sh "$S94_PRIVATE/discovery-find-emitter.sh" "$S94_PRIVATE" boundary "$MAX_FILE_BYTES" '{}' + -prune ')' -o '(' '(' -type d -o -type l
    # Trusted catalog patterns provide all authoritative source basenames.
    while IFS="$TAB" read -r dn_id dn_roles dn_kind dn_pattern dn_mode dn_need dn_sensitive dn_purpose; do
      [ "$dn_kind" = sas_home ] || continue
      set -- "$@" -o -iname "${dn_pattern##*/}"
    done < "$CATALOG"
    for dn_pattern in 'sasv9*.cfg' 'sasenv*' 'logconfig*.xml' 'log4j*.xml' 'install.properties' \
      'DeploymentRegistry.txt' registry.xml plan.xml '*.response' '*.responsefile' 'SAS94_*.txt' \
      sas.servers sas.servers.pre sas.servers.mid 'level_env*.sh' setenv.sh catalina.sh \
      'MetadataServer*.sh' 'WorkspaceServer*.sh' 'PooledWorkspaceServer*.sh' 'StoredProcessServer*.sh' \
      'BatchServer*.sh' 'SASBatch*.sh' 'ObjectSpawner*.sh' 'ConnectSpawner*.sh' 'ConnectServer*.sh' \
      'OLAPServer*.sh' 'GridServer*.sh' 'SchedulingServer*.sh' DeploymentTesterServer.sh \
      RemoteServices.sh IRStudio.sh 'webinfdsvrc*.sh' 'aacmndbsvrc*.sh' 'dcmcomdsvrc*.sh' \
      tcruntime-ctl.sh hq-agent.sh hq-server.sh geode-locator.sh DIPJobRunner.sh activemq httpdctl '*autoexec*.sas' \
      lsf_daemons startup.prerequisites lsf.shared 'lsf.cluster.*' lsb.queues lsb.hosts lsb.params BackupServer.ini; do
      set -- "$@" -o -iname "$dn_pattern"
    done
  set -- "$@" ')' -exec /bin/sh "$S94_PRIVATE/discovery-find-emitter.sh" "$S94_PRIVATE" extracts "$MAX_FILE_BYTES" '{}' + ')'
  if [ "$dn_proven_count" -gt 0 ]; then set -- "$@" ')'; fi
  if [ "$dn_nested_count" -gt 0 ]; then set -- "$@" ')'; fi
  run_bounded discovery_home_names "$dn_remaining" "$@"
  dn_state=$CMD_STATE dn_rc=$CMD_RC
  if [ -s "$S94_PRIVATE/native-prune-errors" ]; then
    event component_discovery partial native_boundary_policy_failed "$dscan_root"
    dn_state=partial
  fi
  if [ "${FILE_CONTENT:-extracts}" = original ]; then
    IFS= read -r DISCOVERY_ENTRY_BYTES < "$S94_PRIVATE/native-raw-bytes"
    if [ -f "$S94_PRIVATE/native-raw-limited" ]; then
      DISCOVERY_ENTRY_LIMITED=yes
      event component_discovery partial raw_directory_entries_byte_limit "$dscan_root"
    fi
  fi
  if [ "$dn_state" != completed ]; then
    event component_discovery partial "native_name_discovery_incomplete_exit_$dn_rc" "$dscan_root"
    return 1
  fi
  # A fast child may exit between runner polls. Validate its final output too.
  if ! file_size "$CMD_OUT" || [ "$FSIZE" -gt "$MAX_FILE_BYTES" ]; then
    event component_discovery partial native_name_index_byte_limit "$dscan_root"; return 1
  fi
  cp "$CMD_OUT" "$S94_PRIVATE/discovery-native-index" || { event component_discovery failed native_index_copy_failed "$dscan_root"; return 0; }
  # Keep candidate ancestry, topology signatures and the literal log-directory
  # names exported below, even with no candidate files. Names do not prove use.
  if ! S94_NATIVE_ROOT=$dscan_root awk -F '\t' -v maxdepth="$MAX_DEPTH" '
    function keep(p, q) {while(p!=root && index(p,root "/")==1){selected[p]=1;q=p;sub(/\/[^\/]*$/,"",p);if(q==p)break}}
    BEGIN {root=ENVIRON["S94_NATIVE_ROOT"]}
    FNR==NR {if($0~/c_named\["/){s=$0;sub(/^.*c_named\["/,"",s);sub(/".*$/,"",s);named[s]=1}next}
    $1=="U" {unsafe++;next}
    $1=="B" {kind[$2]="D";keep($2);next}
    $1=="F" || $1=="L" {kind[$2]=$1;keep($2);next}
    $1=="D" {kind[$2]=$1;tail=substr($2,length(root)+2);depth=gsub(/\//,"/",tail)+1;b=tolower($2);sub(/^.*\//,"",b);parent=tolower($2);sub(/\/[^\/]*$/,"",parent);sub(/^.*\//,"",parent)
      if(depth==1 || depth==maxdepth+1 || $2~/\/(Logs|logs)$/ || b in named || b~/^lev[0-9]+$/ || parent=="webappserver" || (b=="9.4" && parent=="sasfoundation") || b=="product_data" || b~/^sampleplans__/ || b~/^template_(unx|win|usermods)$/) keep($2)
    }
    END {if(unsafe)print "0\tU\t" unsafe;for(p in selected){tail=substr(p,length(root)+2);depth=gsub(/\//,"/",tail)+1;if(kind[p]!="")print depth "\t" kind[p] "\t" p}}
  ' "$COMPONENTS_AWK" "$S94_PRIVATE/discovery-native-index" > "$S94_PRIVATE/discovery-native-unsorted"; then
    event component_discovery failed native_index_projection_failed "$dscan_root"; return 0
  fi
  if ! sort -t "$TAB" -k1,1n -k3,3 "$S94_PRIVATE/discovery-native-unsorted" > "$S94_PRIVATE/discovery-native-selected"; then
    event component_discovery failed native_index_sort_failed "$dscan_root"; return 0
  fi
  : > "$S94_PRIVATE/discovery-native-blocked"
  dn_root=$dscan_root
  while IFS="$TAB" read -r dn_depth dn_type dscan_path; do
    if [ "$dn_type" = U ]; then event component_discovery partial "native_unsafe_names_excluded=$dscan_path" "$dn_root"; continue; fi
    discovery_check_time || return 0
    dn_blocked=no
    while IFS= read -r dn_boundary; do case $dscan_path in "$dn_boundary"/*) dn_blocked=yes; break;; esac; done < "$S94_PRIVATE/discovery-native-blocked"
    [ "$dn_blocked" = no ] || continue
    if ! absolute_safe "$dscan_path"; then
      event component_discovery not_available unsafe_path_or_symlink "$dscan_path"
      if [ -L "$dscan_path" ] && clean_text "$dscan_path"; then
        printf 'entry\t%s\t%s\tsymlink\t%s\tnot_available\t\t\tinventory\tdiscovery_symlink\tcustom\truntime\n' "$dscan_kind" "$dn_root" "$dscan_path" >> "$S94_PRIVATE/discovery-observations"
      fi
      continue
    fi
    if discovery_postgresql_payload "$dscan_path"; then
      event component_discovery not_applicable postgresql_data_payload_excluded "$dscan_path"
      [ "$dn_type" != D ] || printf '%s\n' "$dscan_path" >> "$S94_PRIVATE/discovery-native-blocked"
      continue
    fi
    dscan_dir=${dscan_path%/*}
    discovery_directory_views
    if [ "$dn_type" = F ]; then
      discovery_report_candidate "$dscan_path" || continue
      discovery_file_views
      [ "$DISCOVERY_FILE_ELIGIBLE" = yes ] || continue
    fi
    SCAN_ENTRIES=$((SCAN_ENTRIES+1))
    if [ "$SCAN_ENTRIES" -gt "$MAX_FILES" ]; then SCAN_EXHAUSTED=yes; event component_discovery partial entry_limit "$dn_root"; return 0; fi
    discovery_lifecycle "$dscan_path"
    dscan_state=completed
    if [ "$dn_type" = D ]; then
      if ! readable_dir "$dscan_path"; then
        dscan_state=partial; event component_discovery partial unreadable_directory "$dscan_path"
        printf '%s\n' "$dscan_path" >> "$S94_PRIVATE/discovery-native-blocked"
      elif [ "$DISCOVERY_LIFECYCLE" != runtime ]; then
        dscan_state=partial; event component_discovery partial "${DISCOVERY_LIFECYCLE}_subtree_not_inspected" "$dscan_path"
        printf '%s\n' "$dscan_path" >> "$S94_PRIVATE/discovery-native-blocked"
      elif [ "$dn_depth" -gt "$MAX_DEPTH" ]; then
        dscan_state=partial; event component_discovery partial depth_limit "$dscan_path"
      fi
      printf 'entry\t%s\t%s\tdirectory\t%s\t%s\t\t\t\t\t\t%s\n' "$dscan_kind" "$dn_root" "$dscan_path" "$dscan_state" "$DISCOVERY_LIFECYCLE" >> "$S94_PRIVATE/discovery-observations"
    elif [ "$dn_type" = F ] && [ -f "$dscan_path" ]; then
      dscan_bytes=; [ -r "$dscan_path" ] || dscan_state=not_available
      if file_size "$dscan_path"; then dscan_bytes=$FSIZE; else dscan_state=not_available; fi
      while IFS="$TAB" read -r dv_kind dv_root dv_mode dv_rule dv_roles; do
        [ "$dv_mode" != - ] || dv_mode=; [ "$dv_rule" != - ] || dv_rule=; [ "$dv_roles" != - ] || dv_roles=
        printf 'entry\t%s\t%s\tfile\t%s\t%s\t%s\t\t%s\t%s\t%s\t%s\n' "$dv_kind" "$dv_root" "$dscan_path" "$dscan_state" "$dscan_bytes" "$dv_mode" "$dv_rule" "$dv_roles" "$DISCOVERY_LIFECYCLE" >> "$S94_PRIVATE/discovery-observations"
      done < "$S94_PRIVATE/discovery-file-views"
    fi
  done < "$S94_PRIVATE/discovery-native-selected"
  if [ "$dn_nested_count" -gt 0 ]; then
    event component_discovery completed "native_nested_root_views_deferred=$dn_nested_count" "$dn_root"
  fi
  event component_discovery completed native_sas_home_name_discovery_completed "$dn_root"
  return 0
}

discovery_scan_directory() {
    if ! readable_dir "$dscan_dir"; then event component_discovery partial unreadable_directory "$dscan_dir"; return; fi
    discovery_prepare_home_boundaries
    discovery_native_home && return 0
    if [ -f "$S94_PRIVATE/discovery-completed-directory-paths" ] &&
        grep -F -x "$dscan_dir" "$S94_PRIVATE/discovery-completed-directory-paths" >/dev/null 2>&1; then
      DISCOVERY_REUSED_DIRECTORIES=$((${DISCOVERY_REUSED_DIRECTORIES:-0}+1))
      return
    fi
    discovery_directory_views
    dscan_position=0 dscan_chunk=0
    for dscan_path in "$dscan_dir"/* "$dscan_dir"/.[!.]* "$dscan_dir"/..?*; do
      [ -e "$dscan_path" ] || [ -L "$dscan_path" ] || continue
      dscan_position=$((dscan_position+1))
      [ "$dscan_position" -gt "$dscan_offset" ] || continue
      # A large flat directory must yield to other roots/components. The cursor
      # is only an enumeration offset, never code or an authoritative snapshot.
      if [ "$dscan_chunk" -ge 128 ]; then
        printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$dscan_id" "$dscan_kind" "$dscan_root" "$dscan_depth" "$((dscan_position-1))" "$dscan_dir" >> "$S94_PRIVATE/discovery-queue"
        return
      fi
      dscan_chunk=$((dscan_chunk+1))
      # Check every chunk and every eligible entry. The bounded chunk of at
      # most 128 ignored names has no catalog parsing or content reads; its
      # elapsed time still counts against this root at the next clock check.
      # Large binary directories must not spend a subprocess per ignored name.
      if [ "$dscan_chunk" -eq 1 ]; then discovery_check_time || return 0; fi
      if [ "${FILE_CONTENT:-extracts}" = original ] && [ "${DISCOVERY_ENTRY_LIMITED:-no}" != yes ]; then
        DISCOVERY_ENTRY_BYTES=$((${DISCOVERY_ENTRY_BYTES:-0}+${#dscan_path}+1))
        if [ "$DISCOVERY_ENTRY_BYTES" -le "$MAX_FILE_BYTES" ]; then
          printf '%s\000' "$dscan_path" >> "$S94_PRIVATE/discovery-entries"
        else
          DISCOVERY_ENTRY_LIMITED=yes
          event component_discovery partial raw_directory_entries_byte_limit "$dscan_root"
        fi
      fi
      if [ ! -d "$dscan_path" ] && ! discovery_report_candidate "$dscan_path"; then continue; fi
      if [ "$dscan_chunk" -ne 1 ]; then discovery_check_time || return 0; fi
      if ! absolute_safe "$dscan_path"; then
        event component_discovery not_available unsafe_path_or_symlink "$dscan_path"
        if [ -L "$dscan_path" ] && clean_text "$dscan_path"; then
          printf 'entry\t%s\t%s\tsymlink\t%s\tnot_available\t\t\tinventory\tdiscovery_symlink\tcustom\truntime\n' "$dscan_kind" "$dscan_root" "$dscan_path" >> "$S94_PRIVATE/discovery-observations"
        fi
        continue
      fi
      if discovery_postgresql_payload "$dscan_path"; then
        event component_discovery not_applicable postgresql_data_payload_excluded "$dscan_path"
        continue
      fi
      if [ -f "$dscan_path" ]; then
        discovery_file_views
        [ "$DISCOVERY_FILE_ELIGIBLE" = yes ] || continue
      fi
      SCAN_ENTRIES=$((SCAN_ENTRIES+1))
      if [ "$SCAN_ENTRIES" -gt "$MAX_FILES" ]; then SCAN_EXHAUSTED=yes; event component_discovery partial entry_limit "$dscan_root"; return; fi
      discovery_lifecycle "$dscan_path"
      if [ -d "$dscan_path" ]; then
        dscan_state=completed
        if [ "$DISCOVERY_LIFECYCLE" != runtime ]; then
          dscan_state=partial
          event component_discovery partial "${DISCOVERY_LIFECYCLE}_subtree_not_inspected" "$dscan_path"
        elif [ "$dscan_depth" -lt "$MAX_DEPTH" ]; then
          printf '%s\t%s\t%s\t%s\t0\t%s\n' "$dscan_id" "$dscan_kind" "$dscan_root" "$((dscan_depth+1))" "$dscan_path" >> "$S94_PRIVATE/discovery-queue"
        elif grep -F -x "$dscan_path" "$S94_PRIVATE/discovery-completed-directory-paths" >/dev/null 2>&1; then
          event component_discovery completed depth_boundary_covered_by_completed_directory_scan "$dscan_path"
        else dscan_state=partial; event component_discovery partial depth_limit "$dscan_path"; fi
        printf 'entry\t%s\t%s\tdirectory\t%s\t%s\t\t\t\t\t\t%s\n' "$dscan_kind" "$dscan_root" "$dscan_path" "$dscan_state" "$DISCOVERY_LIFECYCLE" >> "$S94_PRIVATE/discovery-observations"
      elif [ -f "$dscan_path" ]; then
        dscan_state=completed; dscan_bytes=
        [ -r "$dscan_path" ] || dscan_state=not_available
        if file_size "$dscan_path"; then dscan_bytes=$FSIZE; else dscan_state=not_available; fi
        while IFS="$TAB" read -r dv_kind dv_root dv_mode dv_rule dv_roles; do
          [ "$dv_mode" != - ] || dv_mode=; [ "$dv_rule" != - ] || dv_rule=; [ "$dv_roles" != - ] || dv_roles=
          printf 'entry\t%s\t%s\tfile\t%s\t%s\t%s\t\t%s\t%s\t%s\t%s\n' "$dv_kind" "$dv_root" "$dscan_path" "$dscan_state" "$dscan_bytes" "$dv_mode" "$dv_rule" "$dv_roles" "$DISCOVERY_LIFECYCLE" >> "$S94_PRIVATE/discovery-observations"
        done < "$S94_PRIVATE/discovery-file-views"
      fi
    done
    printf '%s\n' "$dscan_dir" >> "$S94_PRIVATE/discovery-completed-directory-paths"
    printf '%s\t%s\n' "$dscan_dir" "$dscan_root" >> "$S94_PRIVATE/discovery-completed-directories"
}

discovery_scan_roots() {
  : > "$S94_PRIVATE/discovery-queue"
  : > "$S94_PRIVATE/discovery-completed-directory-paths"
  : > "$S94_PRIVATE/discovery-completed-directories"
  : > "$S94_PRIVATE/discovery-proven-boundaries"
  : > "$S94_PRIVATE/discovery-boundary-proofs"
  : > "$S94_PRIVATE/discovery-boundary-prepared-homes"
  discovery_boundary_validator_prepare
  DISCOVERY_REUSED_DIRECTORIES=0
  # Every matching root for one path is an ancestor of that path; longer roots
  # are therefore deeper. Sort once, not once per directory or file.
  awk -F '\t' '{print length($2) "\t" NR "\t" $1 "\t" $2}' "$S94_PRIVATE/discovery-roots" |
    sort -k1,1nr -k2,2n > "$S94_PRIVATE/discovery-ordered-view-roots"
  DISCOVERY_CLOCK=proc DISCOVERY_CLOCK_SCALE=100
  if ! discovery_clock; then DISCOVERY_CLOCK=wall DISCOVERY_CLOCK_SCALE=1; fi
  DISCOVERY_CATALOG_DIRECTORY=$S94_PRIVATE/discovery-catalog
  mkdir -m 700 "$DISCOVERY_CATALOG_DIRECTORY" || fail 'Não foi possível preparar o catálogo de descoberta.'
  for dc_kind in config sas_home depot grid logs additional; do
    awk -F '\t' -v kind="$dc_kind" 'NR==1 || $3==kind' "$CATALOG" > "$DISCOVERY_CATALOG_DIRECTORY/$dc_kind" || fail 'Não foi possível selecionar o catálogo de descoberta.'
  done
  discovery_native_prepare
  dscan_id=0 SCAN_EXHAUSTED=no
  # Seed every root before descending into any of them. A template/asset root
  # explicitly supplied by an operator still remains an inventoried boundary.
  while IFS="$TAB" read -r dscan_kind dscan_root; do
    dscan_id=$((dscan_id+1))
    if discovery_postgresql_payload "$dscan_root"; then
      event component_discovery not_applicable postgresql_data_payload_excluded "$dscan_root"
      continue
    fi
    discovery_lifecycle "$dscan_root"
    dscan_state=completed
    if [ "$DISCOVERY_LIFECYCLE" != runtime ]; then
      dscan_state=partial
      event component_discovery partial "${DISCOVERY_LIFECYCLE}_subtree_not_inspected" "$dscan_root"
    else
      printf '%s\t%s\t%s\t0\t0\t%s\n' "$dscan_id" "$dscan_kind" "$dscan_root" "$dscan_root" >> "$S94_PRIVATE/discovery-queue"
      printf '0\n' > "$S94_PRIVATE/discovery-time-$dscan_id"
    fi
    printf 'entry\t%s\t%s\tdirectory\t%s\t%s\t\t\t\t\t\t%s\n' "$dscan_kind" "$dscan_root" "$dscan_root" "$dscan_state" "$DISCOVERY_LIFECYCLE" >> "$S94_PRIVATE/discovery-observations"
  done < "$S94_PRIVATE/discovery-roots"
  while IFS="$TAB" read -r dscan_id dscan_kind dscan_root dscan_depth dscan_offset dscan_dir; do
    [ ! -f "$S94_PRIVATE/discovery-timeout-$dscan_id" ] || continue
    IFS= read -r dscan_spent < "$S94_PRIVATE/discovery-time-$dscan_id"
    if ! discovery_clock; then
      event component_discovery partial scan_clock_unavailable "$dscan_root"
      : > "$S94_PRIVATE/discovery-timeout-$dscan_id"
      continue
    fi
    dscan_start=$dscan_now
    discovery_scan_directory
    if ! discovery_clock; then
      event component_discovery partial scan_clock_unavailable "$dscan_root"
      : > "$S94_PRIVATE/discovery-timeout-$dscan_id"
      continue
    fi
    case $dscan_start:$dscan_now in *[!0-9:]*|:) ;; *)
      if [ "$dscan_now" -ge "$dscan_start" ]; then printf '%s\n' "$((dscan_spent+dscan_now-dscan_start))" > "$S94_PRIVATE/discovery-time-$dscan_id"; fi;;
    esac
    [ "$SCAN_EXHAUSTED" = no ] || break
  done < "$S94_PRIVATE/discovery-queue"
  event component_discovery completed "overlapping_directory_enumerations_reused=$DISCOVERY_REUSED_DIRECTORIES"
}

discovery_classify() {
  S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED S94_OFFLINE=$OFFLINE \
    awk -v mode="$1" -v max_entries="$MAX_FILES" -f "$JSON_AWK" -f "$COMPONENTS_AWK" "$S94_PRIVATE/discovery-observations" "$S94_PRIVATE/discovery-outcomes" "$S94_COMPONENT_OBSERVATIONS"
}

# Read only literal installation hints. Never source properties, run a discovered
# program or follow an archived machine's paths on the analysis workstation.
resource_probe() {
  : > "$ri/probe"
  discovery_lower_path "$1"
  retained_configuration "$DISCOVERY_LOWER_VALUE" "$1" && return 1
  [ "$ri_count" -lt "$MAX_FILES" ] && [ "$ri_bytes" -lt "$MAX_TOTAL_BYTES" ] || { ri_limited=yes; return 1; }
  ri_count=$((ri_count+1))
  readable_file "$1" && file_size "$1" && [ "$FSIZE" -le "$MAX_FILE_BYTES" ] || return 1
  ri_bytes=$((ri_bytes+FSIZE))
  [ "$ri_bytes" -le "$MAX_TOTAL_BYTES" ] || { ri_limited=yes; return 1; }
  dd if="$1" of="$ri/input" bs=1024 count=$((FSIZE/1024+1)) 2>/dev/null &&
    [ "$(bytes "$ri/input")" -eq "$FSIZE" ] || return 1
  S94_SOURCE=$1 S94_COMPONENT_OBSERVATIONS= awk -v mode="$2" -v resource_index=1 \
    -f "$JSON_AWK" -f "$FILES_AWK" "$ri/input" > "$ri/probe" 2>/dev/null
}

resource_unique() {
  awk -F '\t' -v k="$1" '$1==k {if(seen && v!=$2) conflict=1; v=$2; seen=1} END{if(!conflict && seen) print v}' "$2"
}

wizard_hint() {
  resource_probe "$1" wizard_paths && [ -s "$ri/probe" ] || return
  cat "$ri/probe" >> "$ri/hints"
  printf '%s\n' "$1" >> "$ri/wizard"
}

resource_plan() {
  [ -z "$PLAN" ] && [ -n "$1" ] && [ -n "$2" ] || return
  case $1 in *.xml|*.XML) ;; *) return;; esac
  [ "$ri_count" -lt "$MAX_FILES" ] || { ri_limited=yes; return; }
  absolute_safe "$1" || return
  if grep -F -x "$2:$1" "$ri/checked-plans" >/dev/null 2>&1; then return; fi
  printf '%s\n' "$2:$1" >> "$ri/checked-plans"
  resource_probe "$1" xml || return
  # A configured reference is sufficient for a structurally valid original.
  # Copies and other plans require an independently evidenced order match.
  awk -F '\t' 'FILENAME==ARGV[1] {ids[$1]=1; next}
    $1=="plan" {valid=1} $1=="plan_order" {if($2 in ids) hit=1; else foreign=1}
    END{exit !(valid && !foreign && (hit || rank=="1" || rank=="3"))}' \
    "$ri/orders" "$ri/probe" rank="$2" || return
  printf '%s\t%s\n' "$2" "$1" >> "$ri/plans"
}

# Folder names are file selectors only. Never feed them to plan matching
# or emit them as installation evidence when the registry probe is incomplete.
resource_media_folders() {
  readable_dir "$1" || return
  for rm_dir in "$1"/*; do
    [ -d "$rm_dir" ] || continue
    ri_count=$((ri_count+1))
    if [ "$ri_count" -gt "$MAX_FILES" ]; then ri_limited=yes; return; fi
    rm_id=${rm_dir##*/}
    case $rm_id in [!A-Za-z0-9]*|*[!A-Za-z0-9_-]*) continue;; esac
    [ "${#rm_id}" -le 64 ] && readable_dir "$rm_dir" || continue
    for rm_name in "$2" "$3"; do
      [ -e "$rm_dir/$rm_name" ] || [ -L "$rm_dir/$rm_name" ] || continue
      report_file_allowed "$rm_dir/$rm_name" || continue
      printf '%s\n' "$rm_id" >> "$ri/folders"
      break
    done
  done
}

resource_depot() {
  readable_dir "$1/order_data" || { [ "$FILE_CONTENT" = original ] && readable_dir "$1/install_doc"; } || return
  while IFS= read -r rd_id; do
    for rd_xml in "$1/order_data/$rd_id/order.xml" "$1/order_data/$rd_id/order_ext.xml"; do
      resource_probe "$rd_xml" xml || continue
      if [ "$(resource_unique media "$ri/probe")" = "$rd_id" ]; then
        printf '%s\n' "$1" >> "$rd_target"
        return
      fi
    done
  done < "$ri/orders"
  # Without an XML match, restrict this child to the commercial files.
  # Do not enable SID, Plan or occupancy probes on a folder name alone.
  [ "$FILE_CONTENT" = original ] || return
  if [ ! -s "$ri/media-orders" ]; then
    printf '%s\n' "$1" >> "$ri/media-only"
    return
  fi
  while IFS= read -r rd_id; do
    for rd_file in "$1/order_data/$rd_id/order.xml" "$1/order_data/$rd_id/order_ext.xml" \
                   "$1/install_doc/$rd_id/soi.html" "$1/install_doc/$rd_id/ordersummary.html"; do
      [ -e "$rd_file" ] || [ -L "$rd_file" ] || continue
      printf '%s\n' "$1" >> "$ri/media-only"
      return
    done
  done < "$ri/media-orders"
}

resource_media_path() {
  rd_path=${1%/}
  rd_target=$ri/${2:-depots}
  case "$OUTPUT_ROOT/" in "$rd_path/"*) rd_path=;; esac
  if [ -n "$rd_path" ] && [ "$rd_path" != / ] && readable_dir "$rd_path"; then
    if readable_dir "$rd_path/order_data"; then
      printf '%s\n' "$rd_path" >> "$rd_target"
    elif [ "$FILE_CONTENT" = original ] && readable_dir "$rd_path/install_doc"; then
      printf '%s\n' "$rd_path" >> "$ri/media-only"
    else
      rd_parent=no
      for rd_child in "$rd_path"/*/order_data "$rd_path"/*/install_doc; do
        readable_dir "$rd_child" || continue
        case $rd_child in */install_doc)
          [ "$FILE_CONTENT" = original ] && ! readable_dir "${rd_child%/*}/order_data" || continue;;
        esac
        rd_parent=yes
        resource_depot "${rd_child%/*}"
      done
      if [ "$rd_parent" = no ] && [ -n "$DEPOT" ]; then MEASURE_DEPOT=$DEPOT; fi
    fi
  fi
}

discover_installation_resources() {
  ri=$S94_PRIVATE/resources ri_count=0 ri_bytes=0 ri_limited=no AUTO_PLAN= MEASURE_DEPOT=
  mkdir "$ri" || return
  for rs in hints plans wizard depots media-only properties homes checked-plans; do : > "$ri/$rs"; done
  while IFS="$TAB" read -r rk rp; do
    case $rk in
      sas_home)
        printf '%s\n' "$rp" >> "$ri/homes"
        for rf in "$rp/deploymntreg/registry.xml" "$rp"/SASDeploymentRegistry/*/registry.xml; do
          resource_probe "$rf" xml && cat "$ri/probe" >> "$ri/hints"
        done
        resource_probe "$rp/install.properties" properties && cat "$ri/probe" >> "$ri/hints";;
      config)
        for rf in "$rp/ConfigData/status.xml" "$rp"/*/ConfigData/status.xml; do
          resource_probe "$rf" xml && cat "$ri/probe" >> "$ri/hints"
        done;;
    esac
  done < "$S94_PRIVATE/discovery-roots"
  awk -F '\t' '$1=="order" && !seen[$2]++ {print $2}' "$ri/hints" > "$ri/orders"
  cp "$ri/orders" "$ri/media-orders" || return
  if [ "$FILE_CONTENT" = original ] && [ ! -s "$ri/orders" ]; then
    : > "$ri/folders"
    while IFS= read -r rh; do
      for rd_local in "$rh"/SASDeploymentManager/*/order_data; do
        resource_media_folders "$rd_local" order.xml order_ext.xml
      done
    done < "$ri/homes"
    sort -u "$ri/folders" > "$ri/media-orders"
  fi
  awk -F '\t' '$3 !~ /^lifecycle_/ && $1 ~ /\/Utilities\/([^/]*[.])?configuration[.]properties$/ {
    if($1 ~ /\/Utilities\/configuration[.]properties$/) print $1; else more[++n]=$1
  } END{for(i=1;i<=n;i++)print more[i]}' "$S94_PRIVATE/discovery-plan" > "$ri/properties"
  while IFS= read -r rf; do
    case $rf in */Utilities/configuration.properties) ;; *) grep -q "^1$TAB" "$ri/plans" && break;; esac
    resource_probe "$rf" properties || continue
    rf_dir=$(resource_unique plan.dir "$ri/probe")
    rf_file=$(resource_unique plan.file "$ri/probe")
    case $rf_file in /*) ;; ?*) [ -n "$rf_dir" ] && rf_file=$rf_dir/$rf_file;; esac
    case $rf in */Utilities/configuration.properties) rf_rank=1;; *) rf_rank=3;; esac
    [ "$OFFLINE" = no ] || continue
    resource_plan "$rf_file" "$rf_rank"
    if [ "$rf_rank" = 1 ] && [ -n "$rf_dir" ] && [ "$rf_dir" != / ] && readable_dir "$rf_dir" &&
       ! grep -q "^1$TAB" "$ri/plans"; then
      for rf_plan in "$rf_dir"/*.xml; do resource_plan "$rf_plan" 2; done
    fi
  done < "$ri/properties"
  ri_start=$(resource_unique sas.startup.location "$ri/hints")
  if [ "$OFFLINE" = no ] && [ -z "$DEPOT" ] && ! readable_dir "$ri_start/order_data"; then
    ri_user=$(resource_unique installer "$ri/hints")
    ri_home=
    if [ -n "$ri_user" ] && has getent; then
      FILE_CONTENT=extracts run_bounded installation_user "$COMMAND_TIMEOUT" getent passwd "$ri_user"
      if [ "$CMD_STATE" = completed ]; then ri_home=$(awk -F: -v u="$ri_user" '$1==u {print $6}' "$CMD_OUT"); fi
    elif [ -z "$ri_user" ] || [ "$ri_user" = "${USER:-}" ]; then ri_home=${HOME:-}; fi
    if [ -n "$ri_home" ] && [ "$ri_home" != / ] && readable_dir "$ri_home"; then
      for rf in "$ri_home"/.sasappdata/SASDeploymentWizard/SDWPrefs.xml "$ri_home"/.sasappdata/SASDeploymentWizard/*/SDWPrefs.xml \
                "$ri_home"/.sasappdata/SASDeploymentWizard/*/*.properties "$ri_home"/.sasappdata/SASDeploymentWizard/*.properties \
                "$ri_home"/.sasappdata/SASDeploymentWizard/*/prefs.xml "$ri_home"/.sasappdata/SASDeploymentWizard/*/SDW*.log \
                "$ri_home"/.sasappdata/SASDeploymentWizard/*/Logs/*.log "$ri_home"/.sasappdata/SASDeploymentWizard/*/sdw*.log "$ri_home"/.java/.userPrefs/com/sas/*/prefs.xml; do
        wizard_hint "$rf"
      done
    fi
    while IFS= read -r rh; do
      for rf in "$rh"/InstallMisc/InstallLogs/*[Dd]eployment[Ww]izard*.log "$rh"/InstallMisc/InstallLogs/*[Ss][Dd][Ww]*.log; do wizard_hint "$rf"; done
    done < "$ri/homes"
  fi
  if [ -n "$DEPOT" ]; then
    resource_media_path "$DEPOT"
  elif [ "$OFFLINE" = no ]; then
    : > "$ri/checked-media"
    for rk in sas.startup.location lastssddir startuplocation; do
      rd_hint=$(resource_unique "$rk" "$ri/hints")
      printf '%s\n' "$rd_hint" >> "$ri/checked-media"
      resource_media_path "$rd_hint"
      [ ! -s "$ri/depots" ] || break
    done
    # Other distinct installation hints can supply commercial files only.
    # Keep the existing priority and ambiguity rules for SID, Plan and du.
    if [ "$FILE_CONTENT" = original ]; then
      awk -F '\t' 'NR==FNR {seen[$0]=1; next}
        $1 ~ /^(sas[.]startup[.]location|lastssddir|startuplocation)$/ && !seen[$2]++ {print $2}' \
        "$ri/checked-media" "$ri/hints" > "$ri/other-media"
      while IFS= read -r rd_hint; do
        resource_media_path "$rd_hint" media-only
      done < "$ri/other-media"
    fi
  fi
  sort -u "$ri/depots" "$ri/media-only" > "$ri/media-depots"
  if [ "$FILE_CONTENT" = original ] && [ ! -s "$ri/orders" ]; then
    while IFS= read -r rd_media; do
      resource_media_folders "$rd_media/order_data" order.xml order_ext.xml
      resource_media_folders "$rd_media/install_doc" soi.html ordersummary.html
    done < "$ri/media-depots"
    sort -u "$ri/folders" > "$ri/media-orders"
  fi
  if [ -s "$ri/depots" ]; then
    MEASURE_DEPOT=$(awk 'NR==1{v=$0} END{if(NR==1) print v}' "$ri/depots")
    while IFS= read -r rd; do
      for rf in "$rd/plan.xml" "$rd"/plan_files/*.xml "$rd"/plan_files/*/*.xml; do resource_plan "$rf" 5; done
    done < "$ri/depots"
  fi
  awk -F '\t' '$3 !~ /^lifecycle_/ && $1 ~ /\/Utilities\/plan([.][^/]*)?[.]xml$/ {print $1}' "$S94_PRIVATE/discovery-plan" > "$ri/history"
  while IFS= read -r rf; do resource_plan "$rf" 4; done < "$ri/history"
  if [ "$ri_limited" = yes ]; then
    event installation_resources partial candidate_limit
    MEASURE_DEPOT=
    : > "$ri/depots"
    : > "$ri/media-depots"
    cp "$ri/orders" "$ri/media-orders"
    : > "$ri/plans"
    return
  fi
  AUTO_PLAN=$(awk -F '\t' '!rank || $1<rank {rank=$1; p=$2; conflict=0} $1==rank && p!=$2 {conflict=1} END{if(!conflict) print p}' "$ri/plans")
}

commercial_source() {
  if ! report_file_allowed "$1" "$2"; then
    event installation_resources not_applicable commercial_source_excluded "$1"
  elif readable_file "$1"; then
    process_file "$1" "$2" "$3" all "$4"
  elif ! absolute_safe "$1"; then
    event installation_resources not_available commercial_source_unsafe_or_link "$1"
  elif [ -e "$1" ]; then
    event installation_resources not_available commercial_source_unreadable_or_not_regular "$1"
  elif [ "$FILE_CONTENT" = original ]; then
    event installation_resources not_available "not_found_within_selected_roots_and_bounds;optional" "$1"
  fi
}

collect_installation_resources() {
  [ -d "$ri" ] || return
  if [ -n "$MEASURE_DEPOT" ] && [ "$OFFLINE" = no ]; then
    scalar_fact sas_installation sas.media_accessible "$MEASURE_DEPOT" "$MEASURE_DEPOT" 'identified local Depot directory; current access only' confirmed filesystem_inventory
  fi
  while IFS= read -r rf; do process_file "$rf" wizard_paths wizard_resource all; done < "$ri/wizard"
  if [ -z "$AUTO_PLAN" ] && [ -s "$ri/plans" ]; then event deployment_plan partial ambiguous_applicable_plans; fi
  if [ -n "$AUTO_PLAN" ]; then
    case $AUTO_PLAN in */Utilities/plan.*.xml) rp_kind=historical_plan;; *) rp_kind=matched_plan;; esac
    process_file "$AUTO_PLAN" xml "$rp_kind" all
  fi
  while IFS= read -r rh; do
    if readable_file "$rh/install.properties"; then process_file "$rh/install.properties" properties home_install_properties all; fi
    for rf in "$rh/deploymntreg/registry.xml" "$rh"/SASDeploymentRegistry/*/registry.xml; do
      readable_file "$rf" && process_file "$rf" xml registry_xml all
    done
    while IFS= read -r ro; do
      for rd_local in "$rh"/SASDeploymentManager/*/order_data; do
        readable_dir "$rd_local" || continue
        for rf in "$rd_local/$ro/order.xml" "$rd_local/$ro/order_ext.xml"; do
          commercial_source "$rf" commercial local_order "$ro"
        done
      done
    done < "$ri/media-orders"
  done < "$ri/homes"
  while IFS= read -r rd; do
    while IFS= read -r ro; do
      if [ ! -s "$ri/orders" ] && [ ! -d "$rd/order_data/$ro" ] && [ ! -d "$rd/install_doc/$ro" ]; then continue; fi
      for rf in "$rd/order_data/$ro/order.xml" "$rd/order_data/$ro/order_ext.xml"; do
        commercial_source "$rf" commercial depot_order "$ro"
      done
      for rf in "$rd/install_doc/$ro/soi.html" "$rd/install_doc/$ro/ordersummary.html"; do
        commercial_source "$rf" order_summary depot_summary "$ro"
      done
    done < "$ri/media-orders"
  done < "$ri/media-depots"
  while IFS= read -r rd; do
    for rf in "$rd"/sid_files/*.txt "$rd"/sid_files/*.sid "$rd"/SAS94_*.txt; do
      ri_count=$((ri_count+1))
      if [ "$ri_count" -gt "$MAX_FILES" ]; then event installation_resources partial entry_limit; return; fi
      readable_file "$rf" && process_file "$rf" sid depot_sid all
    done
  done < "$ri/depots"
}


discover_components() {
  : > "$S94_PRIVATE/discovery-roots"; : > "$S94_PRIVATE/discovery-observations"; : > "$S94_PRIVATE/discovery-outcomes"
  : > "$S94_PRIVATE/discovery-entries"
  DISCOVERY_ENTRY_BYTES=0 DISCOVERY_ENTRY_LIMITED=no
  S94_DISCOVERY_OUTCOMES=$S94_PRIVATE/discovery-outcomes
  S94_COMPONENT_OBSERVATIONS=$S94_PRIVATE/discovery-endpoints
  export S94_COMPONENT_OBSERVATIONS
  : > "$S94_COMPONENT_OBSERVATIONS"
  printf '%s\n' "$CONFIG_ROOTS" > "$S94_PRIVATE/discovery-config-roots"
  while IFS= read -r dc_root; do discovery_add_root config "$dc_root"; done < "$S94_PRIVATE/discovery-config-roots"
  printf '%s\n' "$SAS_HOMES" > "$S94_PRIVATE/discovery-home-roots"
  while IFS= read -r dc_root; do discovery_add_root sas_home "$dc_root"; done < "$S94_PRIVATE/discovery-home-roots"
  if [ -n "$DEPOT" ] && [ -d "$DEPOT/order_data" ]; then discovery_add_root depot "$DEPOT"; fi
  for dc_root in "$GRID_ROOT" "${LSF_ENVDIR:-}" "${LSF_CONFDIR:-}"; do discovery_add_root grid "$dc_root"; done
  printf '%s\n' "$LOG_ROOTS" > "$S94_PRIVATE/discovery-log-roots"
  while IFS= read -r dc_root; do discovery_add_root logs "$dc_root"; done < "$S94_PRIVATE/discovery-log-roots"
  printf '%s\n' "$ADDITIONAL_ROOTS" > "$S94_PRIVATE/discovery-additional-roots"
  while IFS= read -r dc_root; do discovery_add_root additional "$dc_root"; done < "$S94_PRIVATE/discovery-additional-roots"
  discovery_process_manager
  discovery_runtime
  if [ "${PM_OBSERVED:-no}" = yes ] && [ -z "${PM_ROOT:-}" ]; then
    if [ "$NONINTERACTIVE" = no ]; then
      path_prompt 'Configuração Process Manager (pasta de js.conf)' '' dir
      PM_ROOT=$P_RESULT
      discovery_process_manager
    fi
    [ -n "${PM_ROOT:-}" ] || event process_manager partial configuration_directory_not_located
  fi
  discovery_scan_roots
  discovery_classify plan > "$S94_PRIVATE/discovery-plan" || fail 'Não foi possível classificar a descoberta.'
  discover_installation_resources
  discovery_classify preview > "$S94_PRIVATE/discovery-preview" || fail 'Não foi possível preparar a revisão dos componentes.'
}

selected_role_applies() {
  case ,$SELECTED_ROLES, in *,auto,*|*,all,*) return 0;; esac
  case ,$1, in *,all,*) return 0;; esac
  sa_roles=$(printf '%s' "$1" | tr ',' ' ')
  for sa_role in $sa_roles; do case ,$SELECTED_ROLES, in *,$sa_role,*) return 0;; esac; done
  return 1
}

summary_paths() {
  sp_label=$1 sp_paths=$2
  while IFS= read -r sp_path; do
    [ -z "$sp_path" ] || say "$sp_label: $sp_path"
  done <<EOF
$sp_paths
EOF
}

collection_summary() {
  section 'Confirmar recolha'
  [ -z "$CLIENT" ] || say "Cliente: $CLIENT"
  say "Ambiente: $ENVIRONMENT"
  say "Servidor: $OBSERVED_HOST"
  if [ "$ALL_IN_ONE_SELECTED" = yes ]; then
    say 'Tiers: Single Machine (All in One)'
  else
    tier_labels "$SELECTED_ROLES" observed
    say "Tiers: $TIER_LABELS"
  fi
  if [ "$ALL_IN_ONE_SELECTED" != yes ] && [ "$DEPLOYMENT_TYPE" = 'Single Machine Deployment' ]; then
    say 'Instalação: uma única máquina'
  fi
  [ "$DEPLOYMENT_TYPE" != 'Multi-Machine Deployment' ] || say 'Instalação: várias máquinas'
  say ''
  summary_paths SASHome "${SAS_HOMES:-não indicada}"
  summary_paths SASConfig "${CONFIG_ROOTS:-não indicada}"
  summary_paths Depot "${MEASURE_DEPOT:-$DEPOT}"
  summary_paths 'Deployment Plan' "${PLAN:-$AUTO_PLAN}"
  summary_paths 'Grid/LSF' "$GRID_ROOT"
  summary_paths 'Process Manager' "$PM_ROOT"
  summary_paths 'Logs adicionais' "$LOG_ROOTS"
  summary_paths 'Outras pastas' "$ADDITIONAL_ROOTS"
  say "Resultados: $OUTPUT_ROOT"
  if [ -n "$META_HOST" ]; then
    say "Servidor Metadata: $META_HOST"
  fi
  say ''
  say 'Informação prevista para o relatório:'
  say '  - Configurações SAS/Web (incluindo a configuração dos logs).'
  say '    Exemplos: sasv9*.cfg, setenv.sh e logconfig*.xml.'
  say '  - Produtos, licenças e plano de instalação, quando disponíveis.'
  [ "$OFFLINE" = yes ] || say '  - Sistema operativo e hardware deste servidor.'
  [ -z "$META_HOST" ] || say '  - Servidores, bibliotecas e ligações do Metadata.'
  if [ "$INCLUDE_ADDITIONAL" = no ]; then
    say 'Âmbito: tiers selecionados e ficheiros comuns.'
  fi
  say ''
  say 'Não altera configurações nem serviços SAS. Não copia dados das tabelas.'
  say 'Lista dos ficheiros no pacote: reports/collected-files.txt'
}

confirm_discovered_components() {
  # The detailed component tree is retained by export_discovered_components.
  # Console length must not grow with every unknown directory/candidate.
  dc_extra=0
  while IFS="$TAB" read -r dc_id dc_type dc_role dc_root dc_state dc_count; do
    if ! selected_role_applies "$dc_role"; then dc_extra=$((dc_extra+1)); fi
  done < "$S94_PRIVATE/discovery-preview"
  if [ "$dc_extra" -gt 0 ]; then
    if [ "$NONINTERACTIVE" = no ] && [ "$INCLUDE_SET" = no ]; then
      say ''
      say 'Foram encontrados ficheiros técnicos além dos tiers selecionados.'
      yes_no_prompt 'Incluir também esses ficheiros? [S/n]: ' yes
      INCLUDE_ADDITIONAL=$YES_NO_RESULT
    fi
  fi
  ROLES=$SELECTED_ROLES
  while IFS="$TAB" read -r dc_id dc_type dc_role dc_root dc_state dc_count; do
    if [ "$INCLUDE_ADDITIONAL" = yes ] || selected_role_applies "$dc_role"; then
      dc_roles=$(printf '%s' "$dc_role" | tr ',' ' ')
      for dc_r in $dc_roles; do add_role "$dc_r"; case $dc_r in grid-control|grid-execution) add_role grid;; esac; done
    fi
  done < "$S94_PRIVATE/discovery-preview"
  collection_summary
  if [ "$FILE_CONTENT" = original ]; then
    say 'O pacote inclui fontes de configuração e saídas de comandos. Pode conter dados sensíveis. Mantenha-o privado.'
  fi
  if [ "$YES" = no ]; then
    [ "$NONINTERACTIVE" = no ] || fail 'Modo não interativo exige --yes para iniciar.'
    yes_no_prompt 'Iniciar a recolha? [S/n]: ' yes
    if [ "$YES_NO_RESULT" = no ]; then CANCELLED=yes; say 'Recolha cancelada. Nenhum pacote foi criado.'; exit 0; fi
  fi
}

collect_grid_licence() {
  # Only literal settings in already selected, bounded Grid snapshots. Do
  # not follow paths in offline input or execute a command to resolve them.
  [ "$FILE_CONTENT" = original ] && [ "$OFFLINE" = no ] || return 0
  for gl_key in LSF_LICENSE_FILE JS_LICENSE_FILE; do
    gl_paths=$S94_PRIVATE/$gl_key
    [ -s "$gl_paths" ] || continue
    gl_path=$(sort -u "$gl_paths" | awk 'NR==1{p=$0} END{if(NR==1)print p}')
    if [ -z "$gl_path" ]; then
      event grid_licence partial conflicting_or_unsupported_configured_paths "$gl_key"
      return
    fi
    case $gl_path in
      /proc/*|/sys/*|/dev/*|/run/*|*/.ssh/*|*/.gnupg/*|"$OUTPUT_ROOT"/*|"$S94_PRIVATE"/*)
        event grid_licence not_applicable restricted_configured_source "$gl_key"; return;;
    esac
    if ! absolute_safe "$gl_path" || ! report_file_allowed "$gl_path" lsf_license; then
      event grid_licence not_applicable unsafe_or_excluded_configured_source "$gl_key"
    else
      process_file "$gl_path" lsf_license configured_grid_licence grid
    fi
    return
  done
  if [ -f "$S94_PRIVATE/grid-configuration" ]; then
    event grid_licence not_available no_local_configured_licence_path
  fi
}

collect_discovered_files() {
  # Read startup controllers and service controls before general configuration consumes
  # the byte budget. Discovery limits and the same symlink/permission policy apply.
  awk -F '\t' '$2=="startup" || $2=="service_control" {print}' "$S94_PRIVATE/discovery-plan" > "$S94_PRIVATE/startup-plan"
  while IFS="$TAB" read -r cf_path cf_parser cf_rule cf_roles cf_id cf_type cf_root; do
    [ -n "$cf_path" ] || continue
    if [ "$INCLUDE_ADDITIONAL" = yes ] || selected_role_applies "$cf_roles"; then
      process_file "$cf_path" "$cf_parser" "$cf_rule" "$cf_roles"
    fi
  done < "$S94_PRIVATE/startup-plan"
  if [ "$FILE_CONTENT" = original ] && [ "$OFFLINE" = no ]; then
    while IFS="$TAB" read -r cf_path cf_parser cf_rule cf_roles cf_id cf_type cf_root; do
      case $cf_parser:$cf_path in grid:*/lsf.conf|grid:*/js.conf) ;; *) continue;; esac
      if [ "$INCLUDE_ADDITIONAL" = yes ] || selected_role_applies "$cf_roles"; then
        process_file "$cf_path" "$cf_parser" "$cf_rule" "$cf_roles"
      fi
    done < "$S94_PRIVATE/discovery-plan"
    collect_grid_licence
  fi
  while IFS="$TAB" read -r cf_path cf_parser cf_rule cf_roles cf_id cf_type cf_root; do
    [ -n "$cf_path" ] || continue
    if [ "$INCLUDE_ADDITIONAL" = yes ] || selected_role_applies "$cf_roles"; then
      process_file "$cf_path" "$cf_parser" "$cf_rule" "$cf_roles"
    else
      inventory "$cf_path" '' '' "$cf_rule" "$cf_roles" partial operator_excluded_additional_component
    fi
  done < "$S94_PRIVATE/discovery-plan"
}

export_discovered_components() {
  # Derived directory metadata only; roots/views and reuse remain reviewable in
  # extracts packages as well as original packages. No source contents here.
  if [ -f "$S94_PRIVATE/discovery-completed-directories" ]; then
    printf 'Directory\tEnumeration root\n' > "$OUT/reports/discovery-directory-scans.txt"
    cat "$S94_PRIVATE/discovery-completed-directories" >> "$OUT/reports/discovery-directory-scans.txt"
    printf 'Catalog view\tSelected root\n' > "$OUT/reports/discovery-catalog-views.txt"
    cat "$S94_PRIVATE/discovery-roots" >> "$OUT/reports/discovery-catalog-views.txt"
  fi
  if [ -s "$S94_PRIVATE/discovery-boundary-proofs" ]; then
    printf 'Boundary\tFamily\tProof source\tBytes\tSHA-256\tLine\n' > "$OUT/reports/discovery-boundary-proofs.txt"
    cat "$S94_PRIVATE/discovery-boundary-proofs" >> "$OUT/reports/discovery-boundary-proofs.txt"
  fi
  if [ "${FILE_CONTENT:-extracts}" = original ]; then
    for dc_input in observations roots outcomes endpoints plan entries; do
      dc_extension=tsv; [ "$dc_input" != entries ] || dc_extension=nul
      dc_source=$S94_PRIVATE/discovery-$dc_input
      [ -f "$dc_source" ] || continue
      S94_CAPTURE_CWD=$S94_PRIVATE S94_CAPTURE_PROBE=discovery_inventory S94_CAPTURE_OUTPUT_FILE=$dc_source
      if ! export_original_file "$dc_source" "gerados/descoberta/$dc_input.$dc_extension" none 'collect_sas94.sh internal:discovery' command; then
        event component_discovery partial raw_discovery_input_not_exported "$dc_input"
      fi
    done
  fi
  if discovery_classify export > "$S94_PRIVATE/components.jsonl"; then
    append_facts "$OUT/collection/sas_configuration/components.jsonl" "$S94_PRIVATE/components.jsonl"
  else event component_export failed classifier_export_failed; fi
  # Export application boundaries independently of the component-array limits.
  # These are discovery observations, not a claim that payloads were collected
  # or that applications are running. No discovered file is opened by this AWK.
  if S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED S94_SOURCE_SHA= \
    awk -F '\t' -f "$JSON_AWK" -f - "$S94_PRIVATE/discovery-observations" > "$S94_PRIVATE/web-inventory.jsonl" <<'AWK'
$1 == "entry" && ($4 == "directory" || $4 == "file") && $12 == "runtime" {
  p=$5
  if (!safe(p) || p !~ /^\// || p ~ /(^|\/)\.\.(\/|$)/) next
  if ($4 == "directory" && p ~ /\/(Logs|logs)$/ && p !~ /\/\.git\// && !dirs[p]++) {
    source=p
    emit("sas.log_directory_inventory","{\"path\":" jquote(p) ",\"directory\":true,\"listed_log_directory\":true,\"existence_verified\":false,\"scan_status\":" jquote($6) "}","confirmed","filesystem_inventory","Observed directory; current contents bounded by discovery limits",0)
  }
  if (p ~ /\/Web\/WebAppServer\/[^\/]+\/sas_webapps\/[^\/]+[.]war(\/|$)/) {
    app=p; sub(/[.]war\/.*$/, ".war", app)
    if (apps[app]++) next
    name=app; sub(/^.*\//,"",name)
    root=app; sub(/\/sas_webapps\/[^\/]+$/,"",root)
    instance=root; sub(/^.*\//,"",instance)
    source=p
    emit("sas.web_application_inventory","{\"application\":" jquote(name) ",\"instance\":" jquote(instance) ",\"instance_root\":" jquote(root) ",\"application_root\":" jquote(app) ",\"listed_path\":" jquote(p) ",\"running_verified\":false,\"content_collected\":false,\"scan_status\":" jquote($6) "}","confirmed","filesystem_inventory","Observed WAR path within a Web application instance; no runtime validation",0)
  }
}
AWK
  then append_facts "$OUT/collection/sas_configuration/web-inventory.jsonl" "$S94_PRIVATE/web-inventory.jsonl"
  else event web_inventory_export failed inventory_projection_failed; fi
  S94_SELECTED=$SELECTED_ROLES S94_EFFECTIVE=$ROLES S94_INCLUDE=$INCLUDE_ADDITIONAL S94_SOURCE=operator_prompt S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    awk -f "$JSON_AWK" -f - > "$S94_PRIVATE/discovery-policy.jsonl" <<'AWK'
BEGIN {emit("collection.discovery.policy","{\"selected_roles\":" s94_string(ENVIRON["S94_SELECTED"]) ",\"effective_roles\":" s94_string(ENVIRON["S94_EFFECTIVE"]) ",\"include_additional\":" jquote(ENVIRON["S94_INCLUDE"]) ",\"scope\":\"bounded local filesystem/process/service discovery; Metadata paths never scanned\",\"search_order\":\"shared breadth-first queue; directories yield after 128 entries\",\"non_runtime_content_policy\":\"reference, historical_candidate and recognized payload boundaries inventoried as partial; contents not interpreted\"}","confirmed","manual_user","discovery scope confirmation",0)}
AWK
  # Keep this final scope record separate: the configuration stream can already
  # be at the importer's 16 MiB limit after file collection.
  append_facts "$OUT/collection/sas_configuration/discovery-policy.jsonl" "$S94_PRIVATE/discovery-policy.jsonl"
}
