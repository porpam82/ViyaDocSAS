# Trusted collector library: identification -> discovery -> classification -> collection.
# This file is sourced only from the distributed collector, never from a SAS installation.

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
        while IFS="$TAB" read -r dp_kind dp_path; do
          absolute_safe "$dp_path" || continue
          if [ "$dp_relevant" = yes ] || discovery_path_in_roots "$dp_path"; then
            dp_relevant=yes; dp_signal=$dp_path; dp_root=$dp_path
            [ "$dp_kind" != config ] || dp_root=${dp_path%/*}
            discovery_add_root config "$dp_root"
            discovery_signal "$dp_path" "$dp_type" process "pid=$dp_pid;name=$dp_name" 'ps and selected /proc path fields' "/proc/$dp_pid/cmdline:$dp_kind"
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
  while IFS="$TAB" read -r dl_id dl_roles dl_root dl_pattern dl_mode dl_need dl_sensitive dl_purpose; do
    case $dl_id in ''|'#'*|id) continue;; esac
    [ "$dl_root" = "$dl_kind" ] || continue
    case $dl_relative in $dl_pattern)
      printf '%s\n' "$dl_id" >> "$S94_PRIVATE/matched"
      if [ -z "$DL_MODE" ] || { [ "$DL_MODE" = inventory ] && [ "$dl_mode" != inventory ]; }; then DL_MODE=$dl_mode; DL_RULE=$dl_id; DL_ROLES=$dl_roles; fi;;
    esac
  done < "$CATALOG"
}

report_file_allowed() {
  # Shared by discovery and process_file: operational log contents, dependency
  # payloads and credential stores do not supply report configuration. Trusted
  # SAS query outputs have their own reader and do not pass through this guard.
  case ${2:-} in log|certificate) return 1;; esac
  rf_lower=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')
  rf_base=${rf_lower##*/}
  case $rf_base in
    *.log|*.log.*|*.out|*.out.*|*_log|*_log.*|*.jar|*.class|*.so|*.so.*|*.dll|*.a|*.o|\
    *.crt|*.cer|*.pem|*.der|*.key|*.jks|*.p12|*.pfx|*.kdb|*.stash|\
    credentials*.properties|gfsecurity.properties|tomcat-users.xml|metaparms.sas|\
    adminusers.txt|trustedusers.txt) return 1;;
  esac
  case $rf_lower in
    */activemq/conf/users.properties|*/activemq/conf/groups.properties) return 1;;
  esac
  return 0
}

discovery_report_candidate() {
  # Test names before scanning the catalog or charging the file-entry budget.
  # Keep configuration under lib directories: only dependency files are excluded.
  report_file_allowed "$1" || return 1
  case $rf_base in
    *.cfg|*.conf|*.xml|*.properties|*.response|*.responsefile|*.sid|sas94_*.txt|\
    deploymentregistry.txt|sas.servers|sas.servers.pre|sas.servers.mid|\
    *autoexec*.sas|*.sh|sasenv|sasenv_local|sasenv_usermods|\
    lsf.shared|lsf.cluster.*|lsb.queues|lsb.hosts|lsb.params|metadatajournal.dat) return 0;;
  esac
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

discovery_lifecycle() {
  # Recognized distribution assets are not proof of configured services. This
  # policy never sources a path and never treats a Word/example as installation data.
  DISCOVERY_LIFECYCLE=runtime
  dl_lower=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')
  case $dl_lower in
    */sampleplans__*|*/sasstudiobasic/*/template_unx|*/sasstudiobasic/*/template_unx/*|*/sasstudiobasic/*/template_win|*/sasstudiobasic/*/template_win/*|*/sasstudiobasic/*/template_usermods|*/sasstudiobasic/*/template_usermods/*|*/webserver/conf/original|*/webserver/conf/original/*)
      DISCOVERY_LIFECYCLE=reference; return;;
  esac
  case $dl_lower in
    */backup/results/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]t*)
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
    */webserver/conf/backup|*/webserver/conf/backup/*|*/webserver/ssl/old|*/webserver/ssl/old/*)
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
    *.bak|*.bak/*|*.old|*.old/*|*.orig|*.orig/*|*.backup|*.backup/*|*~)
      DISCOVERY_LIFECYCLE=historical_candidate; return;;
  esac
  dl_basename=${dl_lower##*/}
  case $dl_basename in sasv9*.cfg|autoexec*.sas|appserver_autoexec*.sas|omaconfig*.xml|metadataconfig*.xml|context*.xml|agent*.properties|*usermods*.sh|postgresql*.conf|pg_hba*.conf|pg_ident*.conf|aacmndbsvrc*.sh|dcmcomdsvrc*.sh|webinfdsvrc*.sh)
    # Both YYYYMMDD and DDMMYYYY occur in administrator-retained copies. A
    # filename is only a candidate, never proof that a file is inactive.
    case $dl_basename in *_[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].*|*_old*.*)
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

discovery_scan_directory() {
    if ! readable_dir "$dscan_dir"; then event component_discovery partial unreadable_directory "$dscan_dir"; return; fi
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
      # Every enumerated entry still contributes to the time limit and fair
      # directory cursor. Only report candidates consume the file-entry budget.
      # Otherwise thousands of JARs can prevent sasenv/usermods from being read.
      dscan_now=$(date +%s 2>/dev/null)
      case $dscan_start:$dscan_now in *[!0-9:]*|:) ;; *)
        if [ $((dscan_spent+dscan_now-dscan_start)) -ge "$SCAN_SECONDS" ]; then
          : > "$S94_PRIVATE/discovery-timeout-$dscan_id"
          event component_discovery partial active_scan_time_limit "$dscan_root"; return
        fi;;
      esac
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
        discovery_lookup_file "$dscan_kind" "${dscan_path#"$dscan_root/"}"
        report_file_allowed "$dscan_path" "$DL_MODE" || continue
        # Generic technical configuration belongs to configured/custom roots;
        # SASHome/depot payload XML needs a catalog rule or distinctive name.
        if [ -z "$DL_MODE" ]; then
          case $dscan_kind:$rf_base in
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
            *:geode-locator.sh|*:*autoexec*.sas|*:lsf.shared|*:lsf.cluster.*|*:lsb.queues|*:lsb.hosts|*:lsb.params) ;;
            *) continue;;
          esac
        fi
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
        else dscan_state=partial; event component_discovery partial depth_limit "$dscan_path"; fi
        printf 'entry\t%s\t%s\tdirectory\t%s\t%s\t\t\t\t\t\t%s\n' "$dscan_kind" "$dscan_root" "$dscan_path" "$dscan_state" "$DISCOVERY_LIFECYCLE" >> "$S94_PRIVATE/discovery-observations"
      elif [ -f "$dscan_path" ]; then
        dscan_state=completed; dscan_bytes=
        [ -r "$dscan_path" ] || dscan_state=not_available
        if file_size "$dscan_path"; then dscan_bytes=$FSIZE; else dscan_state=not_available; fi
        printf 'entry\t%s\t%s\tfile\t%s\t%s\t%s\t\t%s\t%s\t%s\t%s\n' "$dscan_kind" "$dscan_root" "$dscan_path" "$dscan_state" "$dscan_bytes" "$DL_MODE" "$DL_RULE" "$DL_ROLES" "$DISCOVERY_LIFECYCLE" >> "$S94_PRIVATE/discovery-observations"
      fi
    done
}

discovery_scan_roots() {
  : > "$S94_PRIVATE/discovery-queue"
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
    dscan_spent=$(cat "$S94_PRIVATE/discovery-time-$dscan_id")
    dscan_start=$(date +%s 2>/dev/null)
    discovery_scan_directory
    dscan_now=$(date +%s 2>/dev/null)
    case $dscan_start:$dscan_now in *[!0-9:]*|:) ;; *)
      if [ "$dscan_now" -ge "$dscan_start" ]; then printf '%s\n' "$((dscan_spent+dscan_now-dscan_start))" > "$S94_PRIVATE/discovery-time-$dscan_id"; fi;;
    esac
    [ "$SCAN_EXHAUSTED" = no ] || break
  done < "$S94_PRIVATE/discovery-queue"
}

discovery_classify() {
  S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED S94_OFFLINE=$OFFLINE \
    awk -v mode="$1" -v max_entries="$MAX_FILES" -f "$JSON_AWK" -f "$COMPONENTS_AWK" "$S94_PRIVATE/discovery-observations" "$S94_PRIVATE/discovery-outcomes" "$S94_COMPONENT_OBSERVATIONS"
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
  discovery_add_root depot "$DEPOT"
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
  summary_paths Depot "$DEPOT"
  summary_paths 'Deployment Plan' "$PLAN"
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
  if [ "$YES" = no ]; then
    [ "$NONINTERACTIVE" = no ] || fail 'Modo não interativo exige --yes para iniciar.'
    yes_no_prompt 'Iniciar a recolha? [S/n]: ' yes
    if [ "$YES_NO_RESULT" = no ]; then CANCELLED=yes; say 'Recolha cancelada. Nenhum pacote foi criado.'; exit 0; fi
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
