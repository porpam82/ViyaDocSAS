#!/bin/sh
# Standalone SAS 9.4 collector. POSIX shell + bundled POSIX awk, no Python.
set +x
set +v
set +a
umask 077
ulimit -c 0 2>/dev/null || :
unset S94_PASSWORD S94_SECRET_FILE S94_CERT_REFERENCES S94_COMPONENT_OBSERVATIONS S94_SOURCE S94_SOURCE_SHA S94_SOURCE_KIND S94_HOST S94_COLLECTED_AT S94_PROCESS_LINKS S94_LINKS_FILE S94_CERT_INDEX S94_DISCOVERY_OUTCOMES S94_LOCAL_HOST S94_LOCAL_FQDN S94_CAPTURE_CWD S94_CAPTURE_PROBE S94_CAPTURE_STATUS S94_CAPTURE_EXIT_CODE S94_CAPTURE_OUTPUT_FILE ENV BASH_ENV CDPATH
LC_ALL=C
export LC_ALL
VERSION=5.2.65
SAS_HOME_HINT=${SAS_HOME:-}
SCRIPT_DIR=$(CDPATH= cd -P "$(dirname "$0")" 2>/dev/null && pwd -P) || exit 2
JSON_AWK=$SCRIPT_DIR/sas94_json.awk
SYSTEM_AWK=$SCRIPT_DIR/parse_sas94_system.awk
FILES_AWK=$SCRIPT_DIR/parse_sas94_files.awk
METAPARMS_AWK=$SCRIPT_DIR/parse_metaparms.awk
RESULTS_AWK=$SCRIPT_DIR/parse_sas94_results.awk
HUMAN_AWK=$SCRIPT_DIR/render_sas94_report.awk
CATALOG=$SCRIPT_DIR/file_catalog.tsv
COMPONENTS_AWK=$SCRIPT_DIR/classify_sas94_components.awk
DISCOVERY_LIB=$SCRIPT_DIR/discovery_sas94.sh
ENVIRONMENT_LIB=$SCRIPT_DIR/select_environment.sh
TIERS_LIB=$SCRIPT_DIR/select_tiers.sh
CLIENT= ENVIRONMENT= SERVER_LABEL= ROLES= OUTPUT_ROOT= SAS_HOME= CONFIG_ROOT= SAS_EXE= SAS_CONFIG=
SAS_CONFIG_SET=no SAS_CONFIG_SELECTION=operator-selected
OUTPUT_ROOT_SET=no
REPORT_IDENTITY_APPLICABLE=no SAS_REQUIRED=no TIER_ID=
SAS_EXECUTABLE_SKIPPED=no METADATA_CONNECTION_SKIPPED=no
DEPLOYMENT_TYPE=
ALL_IN_ONE_SELECTED=no
DEPLOYMENT_LOCATOR='deployment_type; scope=complete_environment'
CUSTOMER_WEBSITE=
DOCUMENT_AUTHOR=
REPORT_CUSTOM_CHANGES= REPORT_GROUP_PURPOSES= SUPPORT_ENTITLEMENT=
OS_ACCOUNTS=sas,sasdemo,sassrv
ENGAGEMENT_DATES= CUSTOMER_CONTACTS= SAS_CONTACTS= ENGAGEMENT_PREPARATION= ENGAGEMENT_COLLABORATION= ENGAGEMENT_SCOPE=
DEPOT= PLAN= LOG_ROOTS= ADDITIONAL_ROOTS= GRID_ROOT= PM_ROOT= PM_BIN= PM_OBSERVED=no META_HOST= META_PORT=8561 META_REPOSITORY=Foundation META_USER= ACCOUNT_TYPE=technical TLS_CA=
META_PORT_SET=no META_REPOSITORY_SET=no
OFFLINE=no NONINTERACTIVE=no YES=no SKIP_SAS=no
FILE_CONTENT=original
SKIP_METADATA=no
METADATA_TIER=no METAPARMS_FILE= METAPARMS_PUBLIC= METAPARMS_STATUS=not_found
SAS_HOMES= CONFIG_ROOTS= SELECTED_ROLES= INCLUDE_ADDITIONAL=yes INCLUDE_SET=no
META_COLLECTED=no CANCELLED=no OUTPUT_ROOT_CREATED=no
MAX_FILES=20000 MAX_DEPTH=12 MAX_FILE_BYTES=16777216 MAX_TOTAL_BYTES=268435456 MAX_LOG_BYTES=2097152 MAX_LOG_TOTAL=16777216 LOG_DAYS=7 SAS_TIMEOUT=900 COMMAND_TIMEOUT=30 SCAN_SECONDS=180
REGISTRY_TIMEOUT=60
COMMAND_CWD= COMMAND_OUTPUT_DIR=
STRUCTURED_BYTES=0 STRUCTURED_RECORDS=0
S94_PRIVATE= OUT= CURRENT_PID= SECRET_FILE= TTY_STATE= GROUPED=no
S94_MENU_ACTIVE=no
TAB=$(printf '\t')
NL='
'

say() { printf '%s\n' "$*"; }
fail() { printf 'Erro: %s\n' "$*" >&2; exit 2; }
has() { command -v "$1" >/dev/null 2>&1; }
os_accounts_valid() {
  clean_text "$1" || return 1
  printf '%s\n' "$1" | awk -F, 'NF<1 || NF>32 {exit 1} {for(i=1;i<=NF;i++) if($i!~/^[A-Za-z_][A-Za-z0-9_.@-]*[$]?$/) exit 1}'
}
clean_text() {
  # LC_ALL=C is set before argument validation. A shell character class avoids
  # a grep process on every filesystem safety check and also rejects newline
  # (grep treats it as a record separator, so the former check missed it).
  [ -n "$1" ] && [ "${#1}" -le 4096 ] || return 1
  case $1 in *[[:cntrl:]]*) return 1;; esac
  return 0
}
absolute_path() {
  case $1 in /*) ;; *) return 1;; esac
  case $1 in //*|*/../*|*/..|*/./*|*/.|*"$NL"*|*"$TAB"*) return 1;; esac
  clean_text "$1"
}
absolute_safe() {
  absolute_path "$1" || return 1
  ap=$1
  while [ "$ap" != / ]; do
    [ ! -L "$ap" ] || return 1
    ap=${ap%/*}; [ -n "$ap" ] || ap=/
  done
}
readable_dir() { absolute_safe "$1" && [ -d "$1" ] && [ -r "$1" ] && [ -x "$1" ]; }
readable_file() { absolute_safe "$1" && [ -f "$1" ] && [ -r "$1" ]; }
# The selected SAS launcher may legitimately be a symlink. This exception is
# only for launching SAS, never for scanning/copying files or creating output.
# Keep the original launcher path: resolving it can change $0/SASROOT behavior.
readable_executable() { absolute_path "$1" && [ -f "$1" ] && [ -r "$1" ] && [ -x "$1" ]; }
executable_error() {
  if ! absolute_path "$1"; then say 'Indique o caminho absoluto do executável SAS, sem segmentos . ou .. nem caracteres de controlo.'
  elif [ -L "$1" ] && [ ! -e "$1" ]; then say 'O link do executável não permite aceder ao destino: pode estar quebrado, ser circular ou faltar permissão de acesso.'
  elif [ ! -e "$1" ]; then say 'Executável inexistente ou diretoria sem permissão de acesso.'
  elif [ ! -f "$1" ]; then say 'Indique o ficheiro executável SAS; o caminho indicado não é um ficheiro regular.'
  elif [ ! -r "$1" ]; then say 'Sem permissão de leitura do executável SAS para esta conta.'
  elif [ ! -x "$1" ]; then say 'Sem permissão de execução do SAS para esta conta.'
  else say 'Executável SAS indisponível; confirme o caminho e as permissões.'; fi
}
protect_dir() {
  chmod 700 "$1" 2>/dev/null || fail 'Não foi possível proteger a diretoria de recolha.'
  pd_mode=$(ls -ldn "$1" 2>/dev/null | awk 'NR==1 {print substr($1,1,10)}')
  [ "$pd_mode" = drwx------ ] || fail 'O filesystem não garante permissões privadas 0700; recolha interrompida.'
}
protect_file() {
  chmod 600 "$1" 2>/dev/null || fail 'Não foi possível proteger um ficheiro de recolha.'
  pf_mode=$(ls -ldn "$1" 2>/dev/null | awk 'NR==1 {print substr($1,1,10)}')
  [ "$pf_mode" = -rw------- ] || fail 'O filesystem não garante permissões privadas 0600; recolha interrompida.'
}
section() { printf '\n--- %s ---\n' "$*"; }
prompt() { printf '\n%s' "$1" >&2; IFS= read -r ANSWER || fail 'Entrada terminada antes da confirmação.'; }
yes_no_prompt() {
  yn_label=$1 yn_default=$2
  while :; do
    prompt "$yn_label"
    yn_answer=$(printf '%s' "$ANSWER" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
    case $yn_answer in
      '') YES_NO_RESULT=$yn_default; return;;
      [sS]|[sS][iI][mM]|[yY]|[yY][eE][sS]) YES_NO_RESULT=yes; return;;
      [nN]|[nN][aA][oO]|não|Não|NÃO|[nN][oO]) YES_NO_RESULT=no; return;;
      *) say 'Resposta inválida. Escreva s (sim) ou n (não); Enter aceita a opção em maiúscula.';;
    esac
  done
}
path_error() {
  pe_path=$1 pe_kind=$2
  case $pe_kind in sas_home|sas_config_root) pe_kind=dir;; esac
  if ! absolute_path "$pe_path"; then
    say 'Indique um caminho absoluto, sem segmentos . ou .. nem caracteres de controlo.'
    return
  fi
  pe_parent=$pe_path
  while [ "$pe_parent" != / ]; do
    if [ -L "$pe_parent" ]; then
      say "O caminho contém um link simbólico: $pe_parent. Indique o caminho real."
      return
    fi
    if [ -d "$pe_parent" ] && [ ! -x "$pe_parent" ]; then
      say "Sem permissão para aceder à pasta: $pe_parent"
      return
    fi
    pe_parent=${pe_parent%/*}; [ -n "$pe_parent" ] || pe_parent=/
  done
  if [ ! -e "$pe_path" ]; then say "Caminho inexistente: $pe_path"
  elif [ "$pe_kind" = dir ] && [ ! -d "$pe_path" ]; then say "Este caminho não é uma pasta: $pe_path"
  elif [ "$pe_kind" != dir ] && [ ! -f "$pe_path" ]; then say "Este caminho não é um ficheiro: $pe_path"
  elif [ ! -r "$pe_path" ]; then say "Sem permissão de leitura: $pe_path"
  else say "Não foi possível aceder ao caminho: $pe_path"; fi
}
sas_home_directory() {
  readable_dir "$1" || return 1
  # Installation markers, not a customer-specific absolute path. Web-only
  # SASHome is valid even when it has no Foundation executable.
  for shd_marker in "$1/SASFoundation/9.4" "$1/SASDeploymentManager/9.4" \
      "$1/SASWebApplicationServer/9.4" "$1/SASWebServer/9.4"; do
    readable_dir "$shd_marker" && return 0
  done
  readable_file "$1/deploymntreg/registry.xml" || readable_file "$1/SASDeploymentRegistry/9.4/registry.xml"
}
sas_level_directory() {
  readable_dir "$1" || return 1
  sld_name=${1%/}; sld_name=${sld_name##*/}
  case $sld_name in Lev[0-9]*) sld_number=${sld_name#Lev};; *) return 1;; esac
  case $sld_number in *[!0-9]*) return 1;; *) return 0;; esac
}
sas_config_directory() {
  readable_dir "$1" || return 1
  sas_level_directory "$1" && return 0
  for scd_level in "$1"/Lev[0-9]*; do
    sas_level_directory "$scd_level" && return 0
  done
  return 1
}
path_prompt() {
  pp_label=$1 pp_default=$2 pp_kind=$3
  while :; do
    if [ -n "$pp_default" ]; then
      prompt "$pp_label [$pp_default] (Enter aceita; - salta): "
    elif [ "${4:-}" = batch ]; then
      prompt "$pp_label (Enter para usar o padrão do SAS): "
    else
      prompt "$pp_label (Enter para saltar): "
    fi
    [ -n "$ANSWER" ] || ANSWER=$pp_default
    case $ANSWER in ''|-) P_RESULT=; return;; esac
    case $pp_kind in
      sas_home|sas_config_root)
        if readable_dir "$ANSWER"; then
          if { [ "$pp_kind" = sas_home ] && sas_home_directory "$ANSWER"; } || \
             { [ "$pp_kind" = sas_config_root ] && sas_config_directory "$ANSWER"; }; then
            P_RESULT=${ANSWER%/}; return
          fi
          if [ "$pp_kind" = sas_home ]; then
            say 'Pasta não reconhecida como SASHome. Indique a pasta dos produtos SAS, não a SASConfig.' >&2
          else
            say 'Pasta de configuração inválida: deve conter Lev1, Lev2, etc., ou ser o próprio nível LevN.' >&2
          fi
          continue
        fi;;
    esac
    if { [ "$pp_kind" = dir ] && readable_dir "$ANSWER"; } || { [ "$pp_kind" = file ] && readable_file "$ANSWER"; } || { [ "$pp_kind" = executable ] && readable_executable "$ANSWER"; }; then P_RESULT=${ANSWER%/}; [ -n "$P_RESULT" ] || P_RESULT=/; return; fi
    if [ "$pp_kind" = executable ]; then executable_error "$ANSWER" >&2
    else path_error "$ANSWER" "$pp_kind" >&2; fi
  done
}
suggest() {
  SUGGESTION=
  for sg in "$@"; do
    [ -n "$sg" ] || continue
    if readable_dir "$sg" || readable_file "$sg"; then SUGGESTION=$sg; break; fi
  done
}
suggest_executable() {
  SUGGESTION=
  for se in "$@"; do
    if readable_executable "$se"; then SUGGESTION=$se; break; fi
  done
}
suggest_batch_config() {
  SUGGESTION= BATCH_CANDIDATES= BATCH_COUNT=0
  # The selected Foundation launcher has its own base configuration. Prefer
  # that file over guessing an application context or a Lev1/Lev2 instance.
  if [ -n "$SAS_HOME" ] && [ "$SAS_EXE" = "$SAS_HOME/SASFoundation/9.4/sas" ] && readable_file "$SAS_HOME/SASFoundation/9.4/sasv9.cfg"; then
    SUGGESTION=$SAS_HOME/SASFoundation/9.4/sasv9.cfg
    return
  fi
  [ -n "$CONFIG_ROOT" ] || return 0
  for batch_candidate in "$CONFIG_ROOT"/*/BatchServer/sasv9.cfg "$CONFIG_ROOT"/*/WorkspaceServer/sasv9.cfg \
    "$CONFIG_ROOT"/Lev[0-9]*/*/BatchServer/sasv9.cfg "$CONFIG_ROOT"/Lev[0-9]*/*/WorkspaceServer/sasv9.cfg; do
    readable_file "$batch_candidate" || continue
    BATCH_COUNT=$((BATCH_COUNT+1))
    BATCH_CANDIDATES=${BATCH_CANDIDATES:+$BATCH_CANDIDATES$NL}$batch_candidate
    SUGGESTION=$batch_candidate
  done
  [ "$BATCH_COUNT" -le 1 ] || SUGGESTION=
}
add_role() { case ",$ROLES," in *",$1,"*) ;; *) ROLES=${ROLES:+$ROLES,}$1;; esac; }
parse_roles() {
  case $1 in *[!A-Za-z0-9_,\ -]*) return 1;; esac
  pr_input=$(printf '%s' "$1" | tr ',' ' ')
  ROLES=
  ALL_IN_ONE_SELECTED=no
  for pr in $pr_input; do
    case $pr in
      1|metadata) add_role metadata;; 2|compute) add_role compute;; 3|workspace) add_role workspace;;
      4|object-spawner) add_role object-spawner;; 5|stored-process) add_role stored-process;;
      6|middle-tier) add_role middle-tier;; 7|grid) add_role grid;; 8|web) add_role web;;
      9|all-in-one) ALL_IN_ONE_SELECTED=yes; add_role metadata; add_role compute; add_role workspace; add_role object-spawner; add_role stored-process; add_role middle-tier; add_role web;;
      grid-node) add_role grid-execution; add_role grid;;
      grid-control|grid-execution) add_role "$pr"; add_role grid;;
      visual-analytics|vaar|lasr|auto|all) add_role "$pr";;
      10|custom) add_role custom;; 0) exit 0;; *) return 1;;
    esac
  done
  [ -n "$ROLES" ]
}
parse_menu_roles() {
  case $1 in *[!A-Za-z0-9_,\ -]*) return 1;; esac
  pm_roles=
  for pm in $(printf '%s' "$1" | tr ',' ' '); do
    case $pm in
      1) pm=metadata;; 2) pm=compute;; 3) pm=middle-tier;;
      4) pm=grid-control;; 5) pm=grid-execution;; 6) pm=visual-analytics,vaar;;
      7) pm=all-in-one,all;;
      0) exit 0;;
      8|9|10|a|A|auto|all|all-in-one|custom) return 1;; # Preserve other legacy mappings only in the CLI.
    esac
    pm_roles=${pm_roles:+$pm_roles,}$pm
  done
  parse_roles "$pm_roles"
}
tier_labels() {
  TIER_LABELS= tl_seen=
  for tl_role in $(printf '%s' "$1" | tr ',' ' '); do
    case $tl_role in
      metadata) tl_label=Metadata;;
      compute|workspace|object-spawner|stored-process) tl_label=Compute;;
      middle-tier|web) tl_label='Middle Tier';;
      grid-control) tl_label='Grid Control/Management';;
      grid-execution) tl_label='Grid Node';;
      grid) case ,$1, in *,grid-control,*|*,grid-execution,*) continue;; esac; tl_label='SAS Grid';;
      visual-analytics|vaar) tl_label='Visual Analytics/VAAR';;
      lasr) tl_label=LASR;;
      auto) [ "${2:-}" != observed ] || continue; tl_label='A identificar pelos ficheiros';;
      all) [ "${2:-}" != observed ] || continue; tl_label='Todos os componentes deste servidor';;
      *) continue;;
    esac
    case "|$tl_seen|" in *"|$tl_label|"*) continue;; esac
    tl_seen=${tl_seen:+$tl_seen|}$tl_label
    TIER_LABELS=${TIER_LABELS:+$TIER_LABELS, }$tl_label
  done
  TIER_LABELS=${TIER_LABELS:-Não identificado pelos dados disponíveis}
}
apply_single_machine_selection() {
  [ "$ALL_IN_ONE_SELECTED" = yes ] || return 0
  [ "$DEPLOYMENT_TYPE" != 'Multi-Machine Deployment' ] || fail 'Single Machine (All in One) conflicts with --deployment-type multi.'
  DEPLOYMENT_TYPE='Single Machine Deployment'
  DEPLOYMENT_LOCATOR='role_selection:all-in-one; scope=complete_environment'
}
# Policy is based on the operator selection, before discovery adds roles.
# Canonical ordering makes names stable across different menu/CLI input orders.
selection_policy() {
  REPORT_IDENTITY_APPLICABLE=no SAS_REQUIRED=no TIER_ID=
  case ,$ROLES, in *,metadata,*) REPORT_IDENTITY_APPLICABLE=yes;; esac
  case ,$ROLES, in
    *,metadata,*|*,compute,*|*,workspace,*|*,object-spawner,*|*,stored-process,*|*,grid-execution,*|*,visual-analytics,*|*,vaar,*|*,lasr,*|*,auto,*|*,all,*) SAS_REQUIRED=yes;;
    *,grid,*) case ,$ROLES, in *,grid-control,*) ;; *) SAS_REQUIRED=yes;; esac;;
  esac
  if [ "$ALL_IN_ONE_SELECTED" = yes ]; then
    TIER_ID=SingleMachine REPORT_IDENTITY_APPLICABLE=yes SAS_REQUIRED=yes
  else
    for policy_id in Metadata Compute MiddleTier GridControl GridNode VAAR Grid Auto All Custom; do
      policy_match=no
      case $policy_id in
        Metadata) case ,$ROLES, in *,metadata,*) policy_match=yes;; esac;;
        Compute) case ,$ROLES, in *,compute,*|*,workspace,*|*,object-spawner,*|*,stored-process,*) policy_match=yes;; esac;;
        MiddleTier) case ,$ROLES, in *,middle-tier,*|*,web,*) policy_match=yes;; esac;;
        GridControl) case ,$ROLES, in *,grid-control,*) policy_match=yes;; esac;;
        GridNode) case ,$ROLES, in *,grid-execution,*) policy_match=yes;; esac;;
        VAAR) case ,$ROLES, in *,visual-analytics,*|*,vaar,*|*,lasr,*) policy_match=yes;; esac;;
        Grid) case ,$ROLES, in *,grid-control,*|*,grid-execution,*) ;; *,grid,*) policy_match=yes;; esac;;
        Auto) case ,$ROLES, in *,auto,*) policy_match=yes;; esac;;
        All) case ,$ROLES, in *,all,*) policy_match=yes;; esac;;
        Custom) case ,$ROLES, in *,custom,*) policy_match=yes;; esac;;
      esac
      [ "$policy_match" != yes ] || TIER_ID=${TIER_ID:+$TIER_ID\_}$policy_id
    done
  fi
  if [ "$OUTPUT_ROOT_SET" = no ]; then OUTPUT_ROOT=$SCRIPT_DIR/SAS94-RESULTADOS_$TIER_ID; fi
}
grid_prompt_applicable() {
  case ,$ROLES, in *,grid,*|*,grid-control,*|*,grid-execution,*) return 0;; esac
  for grid_hint in "${LSF_ENVDIR:-}" "${LSF_CONFDIR:-}" "${LSF_TOP:-}" "${JS_ENVDIR:-}" "${JS_TOP:-}"; do
    [ -z "$grid_hint" ] || { readable_dir "$grid_hint" && return 0; }
  done
  has lsid || has bhosts || has jadmin
}
role_applies() {
  case ,$ROLES, in *,auto,*|*,all,*) return 0;; esac
  case ,$1, in *,all,*) return 0;; esac
  ra_list=$(printf '%s' "$1" | tr ',' ' ')
  for ra in $ra_list; do case ,$ROLES, in *,$ra,*) return 0;; esac; done
  return 1
}
kill_descendants() {
  kd_pid=$1
  case $kd_pid in ''|*[!0-9]*) return;; esac
  if has ps; then
    ps -eo pid=,ppid= 2>/dev/null | awk -v root="$kd_pid" '{p[$1]=$2} END {seen[root]=1; for(i=0;i<32;i++) for(n in p) if(p[n] in seen) seen[n]=1; for(n in seen) if(n!=root) print n}' > "$S94_PRIVATE/children" 2>/dev/null
    while IFS= read -r kd_child; do kill -TERM "$kd_child" 2>/dev/null || :; done < "$S94_PRIVATE/children"
  fi
  kill -TERM "$kd_pid" 2>/dev/null || :
}
stop_child() {
  [ -n "$CURRENT_PID" ] || return
  if [ "$GROUPED" = yes ]; then kill -TERM "-$CURRENT_PID" 2>/dev/null || :; else kill_descendants "$CURRENT_PID"; fi
  sleep 1
  if [ "$GROUPED" = yes ]; then kill -KILL "-$CURRENT_PID" 2>/dev/null || :
  else
    if [ -f "$S94_PRIVATE/children" ]; then while IFS= read -r sc_child; do kill -KILL "$sc_child" 2>/dev/null || :; done < "$S94_PRIVATE/children"; fi
    kill -KILL "$CURRENT_PID" 2>/dev/null || :
  fi
  wait "$CURRENT_PID" 2>/dev/null || :
  CURRENT_PID=
}
cleanup() {
  [ "$S94_MENU_ACTIVE" != yes ] || environment_menu_restore || :
  [ -z "$TTY_STATE" ] || stty "$TTY_STATE" 2>/dev/null || :
  TTY_STATE=
  if [ -n "$CURRENT_PID" ]; then stop_child; fi
  unset S94_PASSWORD
  case $S94_PRIVATE in "$OUTPUT_ROOT"/.sas94-private-*) [ ! -L "$S94_PRIVATE" ] && rm -rf "$S94_PRIVATE";; esac
  if [ "$CANCELLED" = yes ]; then
    case $OUT in "$OUTPUT_ROOT"/sas94-*) [ ! -L "$OUT" ] && rm -rf "$OUT";; esac
    [ "$OUTPUT_ROOT_CREATED" != yes ] || rmdir "$OUTPUT_ROOT" 2>/dev/null || :
  fi
}
trap cleanup 0
trap 'printf "\nRecolha interrompida; resultados incompletos não são um pacote validado.\n" >&2; exit 130' 1 2 15

deployment_type() {
  case $1 in
    auto) DEPLOYMENT_TYPE=;;
    1|single|'Single Machine Deployment') DEPLOYMENT_TYPE='Single Machine Deployment';;
    2|multi|'Multi-Machine Deployment') DEPLOYMENT_TYPE='Multi-Machine Deployment';;
    *) return 1;;
  esac
}
website_url() {
  clean_text "$1" || return 1
  # Store only a public website identifier; never connect from the SAS server.
  printf '%s\n' "$1" | awk '
    /^https:\/\/[A-Za-z0-9][A-Za-z0-9.-]*[.][A-Za-z][A-Za-z0-9-]*(\/[A-Za-z0-9._~%\/-]*)?$/ {ok=1}
    END {exit !ok}'
}
engagement_contacts_valid() {
  clean_text "$1" || return 1
  printf '%s\n' "$1" | awk -F ';' '{for (i=1;i<=NF;i++) {n=split($i,c,"|"); if(n!=2 || c[1] !~ /[^[:space:]]/) exit 1}}'
}
report_changes_valid() {
  clean_text "$1" || return 1
  printf '%s\n' "$1" | awk -F ';' '{for(i=1;i<=NF;i++){n=split($i,c,"|");if(n!=5 || c[3]!~/[^[:space:]]/)exit 1}}'
}
usage() {
  cat <<'EOF'
SAS 9.4 — coletor POSIX Shell
  sh collect_sas94.sh
Saída por defeito: SAS94-RESULTADOS_<tiers> dentro da pasta do collector.
Cliente, website e autor: perguntas apenas em Metadata/Single Machine.
Nos restantes tiers, --client é opcional no modo não interativo.
Para mudar a pasta: --output-root /caminho/absoluto/resultados
Opções: --client --environment --server-label --roles --output-root
        --deployment-type auto|single|multi (complete environment, not local roles)
        --customer-website https://www.example.com/ (stored only; no network request)
        --document-author 'Report author name' (manual report attribution)
        --report-custom-changes 'Type | Directory | Filename | Change | Reason; ...'
        --report-group-purposes 'OS Group | Purpose; ...'
        --os-accounts sas,sasdemo,sassrv  (OS accounts for section 6.2; customizable)
        --support-entitlement yes|no|unknown (optional observation; standard report text is unchanged)
        --customer-contacts 'Name | Role; Name | Role' --sas-contacts 'Name | Role'
        Legacy observations: --engagement-dates --engagement-preparation
                             --engagement-collaboration --engagement-scope
        Report date reuses Document History; section 3.3 uses standard text.
        --sas-home --config-root --sas-executable --sas-config --depot --plan
        --sas-config - (usar o padrão do SAS, sem seleção automática)
        --logs (repetível) --additional (repetível) --grid-config --pm-config --tls-ca
        --metadata-server --metadata-port --metadata-repository --metadata-user
        --account-type --skip-sas --offline --non-interactive --yes
        --skip-metadata (recolher ficheiros e SAS local sem consulta Metadata)
        --include-additional yes|no
        --file-content extracts|original (default: original; fontes privadas para análise na aplicação)
--sas-home e --config-root são repetíveis; --roles orienta, não limita a descoberta.
Limites: --max-files --max-depth --max-file-bytes --max-total-bytes
         --sas-timeout --command-timeout --scan-seconds
Legado: --logs procura configurações; logs operacionais ficam excluídos.
        --max-log-bytes --max-log-total --log-days aceites, sem efeito neste âmbito.
Metadata: ligação automática a partir de metaparms.sas no tier Metadata.
Se indisponível, usa entrada interativa oculta. Não existe opção de password.
EOF
}
while [ "$#" -gt 0 ]; do
  case $1 in
    --help|-h) usage; exit 0;; --version) say "$VERSION"; exit 0;;
    --offline) OFFLINE=yes; SKIP_SAS=yes; shift; continue;; --skip-sas) SKIP_SAS=yes; shift; continue;;
    --skip-metadata) SKIP_METADATA=yes; shift; continue;;
    --non-interactive) NONINTERACTIVE=yes; shift; continue;; --yes) YES=yes; shift; continue;;
  esac
  [ "$#" -ge 2 ] || fail 'Falta o valor de uma opção.'
  case $1 in
    --client) CLIENT=$2;; --environment) ENVIRONMENT=$2;; --server-label) SERVER_LABEL=$2;; --roles) parse_roles "$2" || fail 'Funções inválidas.';;
    --deployment-type) deployment_type "$2" || fail 'Use --deployment-type single or multi.';;
    --customer-website) website_url "$2" || fail 'Use a public HTTPS website without credentials, query or fragment.'; CUSTOMER_WEBSITE=$2;;
    --document-author) clean_text "$2" || fail 'Invalid document author.'; DOCUMENT_AUTHOR=$2;;
    --report-custom-changes) report_changes_valid "$2" || fail 'Expected Type | Directory | Filename | Change | Reason.'; REPORT_CUSTOM_CHANGES=$2;;
    --os-accounts) os_accounts_valid "$2" || fail 'Expected up to 32 comma-separated Linux account names.'; OS_ACCOUNTS=$2;;
    --report-group-purposes) engagement_contacts_valid "$2" || fail 'Expected Group | Purpose; Group | Purpose.'; REPORT_GROUP_PURPOSES=$2;;
    --support-entitlement) case $2 in yes|no|unknown) SUPPORT_ENTITLEMENT=$2;; *) fail 'Expected yes, no or unknown.';; esac;;
    --engagement-dates) clean_text "$2" || fail 'Invalid engagement dates.'; ENGAGEMENT_DATES=$2;;
    --customer-contacts) engagement_contacts_valid "$2" || fail 'Expected Name | Role; Name | Role.'; CUSTOMER_CONTACTS=$2;;
    --sas-contacts) engagement_contacts_valid "$2" || fail 'Expected Name | Role; Name | Role.'; SAS_CONTACTS=$2;;
    --engagement-preparation) clean_text "$2" || fail 'Invalid preparation summary.'; ENGAGEMENT_PREPARATION=$2;;
    --engagement-collaboration) clean_text "$2" || fail 'Invalid collaboration summary.'; ENGAGEMENT_COLLABORATION=$2;;
    --engagement-scope) clean_text "$2" || fail 'Invalid engagement scope.'; ENGAGEMENT_SCOPE=$2;;
    --output-root) OUTPUT_ROOT=$2; OUTPUT_ROOT_SET=yes;; --sas-home) [ -n "$SAS_HOME" ] || SAS_HOME=$2; SAS_HOMES=${SAS_HOMES:+$SAS_HOMES$NL}$2;; --config-root) [ -n "$CONFIG_ROOT" ] || CONFIG_ROOT=$2; CONFIG_ROOTS=${CONFIG_ROOTS:+$CONFIG_ROOTS$NL}$2;; --sas-executable) SAS_EXE=$2;; --sas-config) SAS_CONFIG=$2; SAS_CONFIG_SET=yes; [ "$SAS_CONFIG" != - ] || SAS_CONFIG=;;
    --depot) DEPOT=$2;; --plan) PLAN=$2;; --logs) LOG_ROOTS=${LOG_ROOTS:+$LOG_ROOTS$NL}$2;; --additional) ADDITIONAL_ROOTS=${ADDITIONAL_ROOTS:+$ADDITIONAL_ROOTS$NL}$2;;
    --grid-config) GRID_ROOT=$2;; --pm-config) PM_ROOT=$2;; --tls-ca) TLS_CA=$2;; --metadata-server) META_HOST=$2;; --metadata-port) META_PORT=$2; META_PORT_SET=yes;; --metadata-repository) META_REPOSITORY=$2; META_REPOSITORY_SET=yes;;
    --include-additional) case $2 in yes|no) INCLUDE_ADDITIONAL=$2; INCLUDE_SET=yes;; *) fail "Usar --include-additional yes ou no.";; esac;;
    --file-content) case $2 in original|extracts) FILE_CONTENT=$2;; *) fail 'Use --file-content original ou extracts.';; esac;;
    --metadata-user) META_USER=$2;; --account-type) ACCOUNT_TYPE=$2;;
    --max-files) MAX_FILES=$2;; --max-depth) MAX_DEPTH=$2;; --max-file-bytes) MAX_FILE_BYTES=$2;; --max-total-bytes) MAX_TOTAL_BYTES=$2;;
    --max-log-bytes) MAX_LOG_BYTES=$2;; --max-log-total) MAX_LOG_TOTAL=$2;; --log-days) LOG_DAYS=$2;;
    --sas-timeout) SAS_TIMEOUT=$2;; --command-timeout) COMMAND_TIMEOUT=$2; REGISTRY_TIMEOUT=$2;; --scan-seconds) SCAN_SECONDS=$2;;
    *) fail 'Opção desconhecida; consultar --help.';;
  esac
  shift 2
done
apply_single_machine_selection
for dep in awk sed grep cat wc mkdir chmod rm rmdir cp mv date uname tr sort dirname dd ls sleep find env; do has "$dep" || fail "Comando básico necessário indisponível: $dep"; done
for resource in "$SCRIPT_DIR/protect_sas94_source.awk" "$JSON_AWK" "$SYSTEM_AWK" "$FILES_AWK" "$METAPARMS_AWK" "$RESULTS_AWK" "$HUMAN_AWK" "$CATALOG" "$COMPONENTS_AWK" "$DISCOVERY_LIB" "$ENVIRONMENT_LIB" "$TIERS_LIB" "$SCRIPT_DIR/Collect-SAS94-Runtime.sas" "$SCRIPT_DIR/Collect-SAS94-Metadata.sas"; do readable_file "$resource" || fail 'Pacote incompleto; manter os ficheiros distribuídos juntos.'; done
. "$ENVIRONMENT_LIB" || fail 'Menu de ambientes indisponível; pacote incompleto.'
. "$TIERS_LIB" || fail 'Menu de tiers indisponível; pacote incompleto.'
for bound in "$MAX_FILES" "$MAX_DEPTH" "$MAX_FILE_BYTES" "$MAX_TOTAL_BYTES" "$MAX_LOG_BYTES" "$MAX_LOG_TOTAL" "$LOG_DAYS" "$SAS_TIMEOUT" "$COMMAND_TIMEOUT" "$SCAN_SECONDS"; do
  case $bound in ''|*[!0-9]*) fail 'Os limites devem ser inteiros positivos.';; esac
  [ "$bound" -gt 0 ] && [ "$bound" -le 1073741824 ] || fail 'Limite fora do intervalo permitido.'
done
[ "$MAX_DEPTH" -le 16 ] && [ "$MAX_FILES" -le 100000 ] && [ "$SAS_TIMEOUT" -le 86400 ] || fail 'Limites de profundidade, entradas ou sessão excessivos.'
OBSERVED_HOST=$(uname -n 2>/dev/null)
clean_text "$OBSERVED_HOST" || OBSERVED_HOST=unknown
STARTED=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
SERVER_LABEL=${SERVER_LABEL:-$OBSERVED_HOST}
if [ "$NONINTERACTIVE" = no ]; then
  say "SAS 9.4 — recolha técnica | Collector v$VERSION"
  section 'Servidor a analisar'
  say "Servidor detetado automaticamente: $OBSERVED_HOST"
  if [ -z "$ROLES" ]; then select_tiers; apply_single_machine_selection; fi
  selection_policy
  [ -n "$ENVIRONMENT" ] || select_environment
  if [ "$REPORT_IDENTITY_APPLICABLE" = yes ]; then
    section 'Identificação do cliente e do relatório'
    [ -n "$CLIENT" ] || { prompt 'Cliente: '; CLIENT=$ANSWER; }
    if [ -z "$CUSTOMER_WEBSITE" ]; then
      while :; do
        prompt 'Website oficial do cliente (para obter o logótipo; HTTPS; Enter para saltar): '
        [ -n "$ANSWER" ] || break
        if website_url "$ANSWER"; then CUSTOMER_WEBSITE=$ANSWER; break; fi
        printf '\n%s\n' 'Endereço inválido. Exemplo: https://www.exemplo.pt/'
        say 'Use HTTPS, sem utilizador/password, parâmetros (?) ou fragmento (#).'
      done
    fi
    if [ -z "$DOCUMENT_AUTHOR" ]; then
      while :; do
        prompt 'Autor do documento (preenche o campo de autor no relatório; Enter para saltar): '
        [ -n "$ANSWER" ] || break
        if clean_text "$ANSWER"; then DOCUMENT_AUTHOR=$ANSWER; break; fi
        say 'Indique um nome sem caracteres de controlo.'
      done
    fi
  fi
  section 'Onde guardar os resultados'
  say 'Enter guarda na pasta indicada abaixo. Para mudar, escreva outro caminho.'
  say 'A pasta será criada automaticamente se ainda não existir.'
  prompt "Diretoria de resultados [$OUTPUT_ROOT]: "; OUTPUT_ROOT=${ANSWER:-$OUTPUT_ROOT}; OUTPUT_ROOT_SET=yes
  section 'Caminhos SAS'
  if [ -z "$SAS_HOME" ]; then suggest "$SAS_HOME_HINT" "${SASHOME:-}" /opt/sas/SASHome /opt/sas/sashome /opt/sas/sasbin /app/sas/SASHome /app/sas/sashome /opt/SASHome; sas_home_directory "$SUGGESTION" || SUGGESTION=; path_prompt 'SASHome' "$SUGGESTION" sas_home; SAS_HOME=$P_RESULT; fi
  if [ -z "$CONFIG_ROOT" ]; then suggest "${SAS_CONFIG_ROOT:-}" /opt/sas/config /opt/sas/sascfg /app/sas/config; sas_config_directory "$SUGGESTION" || SUGGESTION=; path_prompt 'SASConfig/SASCFG (ou Lev1/Lev2)' "$SUGGESTION" sas_config_root; CONFIG_ROOT=$P_RESULT; fi
  if [ "$SAS_REQUIRED" = yes ] && [ -z "$SAS_EXE" ] && [ "$SKIP_SAS" = no ]; then
    suggest_executable "${SAS_HOME:+$SAS_HOME/SASFoundation/9.4/sas}"
    if [ -n "$SUGGESTION" ]; then SAS_EXE=$SUGGESTION
    else
      say 'Executável SAS não encontrado automaticamente.'
      path_prompt 'Executável SAS' '' executable
      SAS_EXE=$P_RESULT
      [ -n "$SAS_EXE" ] || SAS_EXECUTABLE_SKIPPED=yes
    fi
  fi
  if [ "$SAS_REQUIRED" = yes ] && [ "$SKIP_SAS" = no ] && [ -n "$SAS_EXE" ]; then
    if [ "$SAS_CONFIG_SET" = no ]; then
      suggest_batch_config
      if [ -n "$SUGGESTION" ]; then
        SAS_CONFIG=$SUGGESTION
        SAS_CONFIG_SELECTION=automatically-selected
      else
        if [ "$BATCH_COUNT" -gt 1 ]; then
          say 'Várias configurações batch encontradas:'
          say "$BATCH_CANDIDATES"
        fi
        path_prompt 'Configuração batch (sasv9.cfg)' '' file batch
        SAS_CONFIG=$P_RESULT
        [ -z "$P_RESULT" ] || SAS_CONFIG_SET=yes
      fi
    fi
  fi
  if [ -z "$GRID_ROOT" ] && grid_prompt_applicable; then
    section 'Configuração Grid/LSF'
    suggest "${LSF_ENVDIR:-}" "${LSF_CONFDIR:-}"
    path_prompt 'Configuração Grid/LSF' "$SUGGESTION" dir; GRID_ROOT=$P_RESULT
  fi
fi
selection_policy
if [ "$NONINTERACTIVE" = yes ] && [ "$SAS_REQUIRED" = yes ] && [ "$SKIP_SAS" = no ] && [ -z "$SAS_EXE" ] && [ -n "$SAS_HOME" ]; then
  # Only the selected installation in unattended mode; never another SAS on PATH.
  suggest_executable "$SAS_HOME/SASFoundation/9.4/sas"
  SAS_EXE=$SUGGESTION
fi
SAS_HOMES=${SAS_HOMES:-$SAS_HOME}
CONFIG_ROOTS=${CONFIG_ROOTS:-$CONFIG_ROOT}
if [ -n "$PLAN" ] && readable_dir "$PLAN"; then
  PLAN=${PLAN%/}/plan.xml
  readable_file "$PLAN" || fail 'Não foi encontrado um plan.xml legível na pasta indicada.'
fi
clean_text "$ENVIRONMENT" && clean_text "$SERVER_LABEL" && [ -n "$ROLES" ] || fail 'Indique ambiente, servidor e funções válidos.'
if [ "$REPORT_IDENTITY_APPLICABLE" = yes ] || [ -n "$CLIENT" ]; then clean_text "$CLIENT" || fail 'Indique um cliente válido.'; fi
[ -n "$OUTPUT_ROOT" ] || fail 'Indique a diretoria de resultados.'
OUTPUT_ROOT=${OUTPUT_ROOT%/}; [ -n "$OUTPUT_ROOT" ] || OUTPUT_ROOT=/
absolute_safe "$OUTPUT_ROOT" || fail 'A saída deve ser um caminho absoluto sem links simbólicos ou segmentos relativos.'
for vp in "$SAS_HOME" "$CONFIG_ROOT" "$DEPOT" "$GRID_ROOT" "$PM_ROOT"; do
  [ -z "$vp" ] || absolute_safe "$vp" || fail 'Indique diretorias absolutas reais, sem links ou segmentos relativos.'
  [ -z "$vp" ] || case "$OUTPUT_ROOT/" in "$vp/"*) fail 'A saída tem de ficar fora das diretorias de origem.';; esac
done
for vp in "$PLAN" "$SAS_CONFIG" "$TLS_CA"; do [ -z "$vp" ] || absolute_safe "$vp" || fail 'Indique ficheiros com caminhos absolutos reais.'; done
validate_extra_roots() {
  printf '%s\n' "$LOG_ROOTS" "$ADDITIONAL_ROOTS" "$SAS_HOMES" "$CONFIG_ROOTS" | while IFS= read -r er; do
    [ -n "$er" ] || continue
    absolute_safe "$er" || exit 1
    [ "$er" != / ] || exit 1
    case "$OUTPUT_ROOT/" in "$er/"*) exit 1;; esac
  done
}
validate_extra_roots || fail 'Diretorias adicionais indisponíveis, demasiado amplas ou contendo a saída.'
metaparms_candidates() {
  while IFS= read -r mp_root; do
    [ -n "$mp_root" ] || continue
    for mp_level in "$mp_root" "$mp_root"/Lev[0-9]*; do
      for mp_file in "$mp_level"/*/MetadataServer/metaparms.sas; do
        [ ! -e "$mp_file" ] && [ ! -L "$mp_file" ] || printf '%s\n' "$mp_file"
      done
    done
  done <<EOF
$CONFIG_ROOTS
EOF
}
read_metaparms() {
  readable_file "$1" || return 1
  # Bound even a concurrently growing file. The parser rejects over 64 KiB.
  dd if="$1" bs=1024 count=65 2>/dev/null | awk -v mode="$2" -f "$METAPARMS_AWK" 2>/dev/null
}
select_metaparms() {
  # Never combine a file's credentials with operator-supplied connection fields.
  [ -z "$META_HOST$META_USER" ] && [ "$META_PORT_SET" = no ] && [ "$META_REPOSITORY_SET" = no ] || return 0
  mp_files=$(metaparms_candidates | sort -u)
  [ -n "$mp_files" ] || return 0
  case $mp_files in *"$NL"*) METAPARMS_STATUS=ambiguous; return 0;; esac
  if ! METAPARMS_PUBLIC=$(read_metaparms "$mp_files" public); then
    METAPARMS_PUBLIC=; METAPARMS_STATUS=invalid_or_unreadable; return 0
  fi
  METAPARMS_FILE=$mp_files METAPARMS_STATUS=selected
  while IFS="$TAB" read -r mp_key mp_value; do
    case $mp_key in
      metaserver) META_HOST=$mp_value;; metaport) META_PORT=$mp_value;;
      metarepository) META_REPOSITORY=$mp_value;; metauser) META_USER=$mp_value;;
    esac
  done <<EOF
$METAPARMS_PUBLIC
EOF
  ACCOUNT_TYPE=configured
}
metadata_candidate_paths() {
  printf '%s\n' "$SAS_CONFIG" "${SAS_CONFIG:+${SAS_CONFIG%/*}/sasv9_usermods.cfg}"
  while IFS= read -r mc_root; do
    [ -n "$mc_root" ] || continue
    for mc_level in "$mc_root" "$mc_root"/Lev[0-9]*; do
      if ! readable_dir "$mc_level"; then
        [ ! -e "$mc_level" ] || printf '_status\tambiguous\n'
        continue
      fi
      for mc_name in sasv9.cfg sasv9_usermods.cfg; do
        printf '%s\n' "$mc_level/$mc_name" "$mc_level"/*/"$mc_name" \
          "$mc_level"/*/MetadataServer/"$mc_name" "$mc_level"/*/WorkspaceServer/"$mc_name" \
          "$mc_level"/*/BatchServer/"$mc_name"
      done
    done
  done <<EOF
$CONFIG_ROOTS
EOF
}
metadata_suggestions() {
  # Explicit connection overrides are not combined with another source's port.
  [ -z "$META_HOST" ] || return 0
  ms_values=$(
    metadata_candidate_paths | {
      ms_seen=$NL ms_count=0 ms_total=0
      while IFS= read -r ms_cfg; do
        [ -n "$ms_cfg" ] || continue
        case $ms_cfg in "_status$TAB"*) printf '%s\n' "$ms_cfg"; continue;; esac
        case $ms_seen in *"$NL$ms_cfg$NL"*) continue;; esac
        ms_seen=$ms_seen$ms_cfg$NL
        if ! readable_file "$ms_cfg"; then
          [ ! -e "$ms_cfg" ] || printf '_status\tambiguous\n'
          continue
        fi
        ms_count=$((ms_count+1))
        ms_size=$(ls -ldn "$ms_cfg" 2>/dev/null | awk '{print $5}')
        case $ms_size in ''|*[!0-9]*) printf '_status\tambiguous\n'; break;; esac
        ms_total=$((ms_total+ms_size))
        if [ "$ms_count" -gt 64 ] || [ "$ms_size" -gt 1048576 ] || [ "$ms_total" -gt 8388608 ]; then
          printf '_status\tambiguous\n'; break
        fi
        awk -v mode=suggestions -v suggestion_status=yes -v source="$ms_cfg" -f "$JSON_AWK" -f "$FILES_AWK" "$ms_cfg" 2>/dev/null || printf '_status\tambiguous\n'
      done
    } | awk -F '\t' '
      $1=="_status" {if($2!="ok") bad=1; next}
      NF==2 && $1~/^(metaserver|metaport|metarepository)$/ {
        id=$1 SUBSEP $2
        if(!(id in seen)){seen[id]=1;count[$1]++;value[$1]=$2}
      }
      END {
        for(k in count) if(count[k]>1) bad=1
        if(bad) {print "_status\tambiguous"; exit}
        for(k in count) if(count[k]==1) print k "\t" value[k]
      }'
  )
  while IFS="$TAB" read -r ms_key ms_value; do
    case $ms_key in
      metaserver) META_HOST=$ms_value;;
      metaport) [ "$META_PORT_SET" = yes ] || META_PORT=$ms_value;;
      metarepository) [ "$META_REPOSITORY_SET" = yes ] || META_REPOSITORY=$ms_value;;
      _status) say 'Ligação Metadata ambígua nos ficheiros; indique a ligação a usar.';;
    esac
  done <<EOF
$ms_values
EOF
}
case ,$ROLES, in *,metadata,*) METADATA_TIER=yes;; esac
if [ "$SKIP_METADATA" = yes ] || [ "$METADATA_TIER" = no ]; then META_HOST=; META_USER=; fi
if [ "$NONINTERACTIVE" = yes ] && [ -n "$META_HOST" ]; then fail 'Credenciais Metadata exigem o diálogo interativo; não são aceites em ficheiros/argumentos.'; fi
if [ "$NONINTERACTIVE" = no ] && [ -n "$SAS_EXE" ]; then
  if ! readable_executable "$SAS_EXE"; then executable_error "$SAS_EXE"; say 'A recolha local será conservada e as consultas SAS ficarão por executar.'; SAS_EXE=; fi
fi
if [ "$SKIP_SAS" = no ] && [ "$SKIP_METADATA" = no ] && [ "$METADATA_TIER" = yes ] && readable_executable "$SAS_EXE"; then
  select_metaparms
  if [ -n "$METAPARMS_FILE" ]; then
    say "Ligação Metadata obtida de metaparms.sas: $META_HOST"
  elif [ "$METAPARMS_STATUS" != not_found ]; then
    say 'metaparms.sas indisponível, inválido ou ambíguo; indique a ligação Metadata.'
  fi
fi
if [ "$NONINTERACTIVE" = no ] && [ "$SKIP_SAS" = no ] && [ "$SKIP_METADATA" = no ] && [ "$METADATA_TIER" = yes ] && [ -n "$SAS_EXE" ] && [ -z "$METAPARMS_FILE" ]; then
  metadata_suggestions
  if [ -n "$META_HOST" ]; then
    section "Consulta Metadata: $META_HOST"
  else
    section 'Consulta Metadata (opcional)'
    prompt 'Metadata Server (Enter para saltar): '
    META_HOST=$ANSWER; [ "$META_HOST" != - ] || META_HOST=
  fi
  if [ -n "$META_HOST" ]; then
    case $META_HOST in *[!A-Za-z0-9_.:-]*) fail 'Hostname/IP Metadata inválido.';; esac
    prompt "Porta Metadata [$META_PORT]: "; META_PORT=${ANSWER:-$META_PORT}
    case $META_PORT in ''|*[!0-9]*) fail 'Porta inválida.';; esac
    [ "$META_PORT" -gt 0 ] && [ "$META_PORT" -le 65535 ] || fail 'Porta fora do intervalo.'
    prompt "Repositório Metadata [$META_REPOSITORY]: "; META_REPOSITORY=${ANSWER:-$META_REPOSITORY}
    prompt "Tipo de conta (administrativa/técnica/outra) [$ACCOUNT_TYPE]: "; ACCOUNT_TYPE=${ANSWER:-$ACCOUNT_TYPE}
    if [ -n "$META_USER" ]; then
      prompt "Utilizador Metadata [$META_USER] (Enter aceita; - salta): "
    else
      prompt 'Utilizador Metadata (Enter para saltar): '
    fi
    META_USER=${ANSWER:-$META_USER}; [ "$META_USER" != - ] || META_USER=
    if [ -n "$META_USER" ]; then
      clean_text "$META_REPOSITORY" && clean_text "$META_USER" && clean_text "$ACCOUNT_TYPE" || fail 'Ligação Metadata incompleta.'
      if [ -z "$TLS_CA" ]; then path_prompt 'Ficheiro CA (TLS)' '' file; TLS_CA=$P_RESULT; fi
      has stty && [ -t 0 ] || fail 'A password exige um terminal com stty; não foi lida.'
      TTY_STATE=$(stty -g) || fail 'Não foi possível proteger a entrada.'
      stty -echo || fail 'Não foi possível ocultar a password.'
      printf 'Password Metadata (oculta): ' >&2
      IFS= read -r S94_PASSWORD || fail 'Password não recebida.'
      if stty "$TTY_STATE"; then TTY_STATE=; else fail 'Não foi possível restaurar o terminal.'; fi
      printf '\n' >&2
      clean_text "$S94_PASSWORD" || fail 'Password vazia, excessiva ou com caracteres de controlo.'
    else
      META_HOST= METADATA_CONNECTION_SKIPPED=yes
      say 'Sem consulta Metadata.'
    fi
  else
    METADATA_CONNECTION_SKIPPED=yes
    say 'Sem consulta Metadata.'
  fi
fi
section 'A preparar a recolha'
say 'A procurar ficheiros de configuração SAS. Aguarde...'
[ -d "$OUTPUT_ROOT" ] || OUTPUT_ROOT_CREATED=yes
mkdir -p "$OUTPUT_ROOT" || fail 'Não foi possível criar a diretoria de saída.'
readable_dir "$OUTPUT_ROOT" && [ -w "$OUTPUT_ROOT" ] || fail 'Saída sem permissão de escrita.'
seq=0
while :; do
  seq=$((seq+1)); [ "$seq" -le 100 ] || fail 'Não foi possível criar uma área privada.'
  candidate=$OUTPUT_ROOT/.sas94-private-$$-$seq
  if mkdir -m 700 "$candidate" 2>/dev/null; then S94_PRIVATE=$candidate; protect_dir "$S94_PRIVATE"; break; fi
done
if [ -n "${S94_PASSWORD:-}" ]; then
  SECRET_FILE=$S94_PRIVATE/connection.secret
  : > "$SECRET_FILE"; protect_file "$SECRET_FILE"
  printf '%s\n' "$S94_PASSWORD" > "$SECRET_FILE"; unset S94_PASSWORD
fi
if [ -n "$METAPARMS_FILE" ]; then
  # Revalidate a single private snapshot before using its secret. No %include,
  # argv/environment secret, raw-source export or execution of metaparms.sas.
  mp_snapshot=$S94_PRIVATE/metaparms.snapshot
  : > "$mp_snapshot"; protect_file "$mp_snapshot"
  SECRET_FILE=$S94_PRIVATE/connection.secret
  : > "$SECRET_FILE"; protect_file "$SECRET_FILE"
  if readable_file "$METAPARMS_FILE" && dd if="$METAPARMS_FILE" of="$mp_snapshot" bs=1024 count=65 2>/dev/null &&
     mp_public=$(read_metaparms "$mp_snapshot" public) && [ "$mp_public" = "$METAPARMS_PUBLIC" ] &&
     read_metaparms "$mp_snapshot" secret > "$SECRET_FILE"; then
    METAPARMS_STATUS=loaded
  else
    META_HOST= META_USER= SECRET_FILE= METAPARMS_STATUS=changed_or_unreadable
    say 'Ligação Metadata alterada ou indisponível; recolha local conservada.'
    rm -f "$S94_PRIVATE/connection.secret"
  fi
  rm -f "$mp_snapshot"
  METAPARMS_PUBLIC= mp_public=
fi
S94_SECRET_FILE=$SECRET_FILE
export S94_SECRET_FILE
S94_CERT_REFERENCES=$S94_PRIVATE/certificate-references
export S94_CERT_REFERENCES
: > "$S94_CERT_REFERENCES"
COLLECTION_ID=sas94-$(printf '%s' "$OBSERVED_HOST" | tr -c 'A-Za-z0-9_.-' '_')-$TIER_ID-$(date -u '+%Y%m%dT%H%M%SZ')-$$-$seq
OUT=$OUTPUT_ROOT/$COLLECTION_ID
mkdir -m 700 "$OUT" || fail 'A pasta de resultados já existe ou não pode ser criada.'
protect_dir "$OUT"
mkdir -m 700 "$OUT/collection"
for domain in system hardware network services sas_installation sas_configuration sas_session metadata grid logs security; do mkdir -m 700 "$OUT/collection/$domain"; : > "$OUT/collection/$domain/facts.jsonl"; done
mkdir -m 700 "$OUT/evidence" "$OUT/validation" "$OUT/manifest" "$OUT/reports"
mkdir -m 700 "$OUT/evidence/configuration"
printf 'Source file\tCollection status\tContent delivered\tPackage file\tDetail\n' > "$OUT/reports/collected-files.txt"
: > "$OUT/evidence/files.jsonl"; : > "$OUT/validation/events.jsonl"; : > "$S94_PRIVATE/seen"; : > "$S94_PRIVATE/matched"
: > "$OUT/evidence/original-files.jsonl"
: > "$S94_PRIVATE/original-directories"
: > "$S94_PRIVATE/command-audit.jsonl"
ORIGINAL_COUNT=0 ORIGINAL_BYTES=0 ORIGINAL_DIR_COUNT=0 ORIGINAL_INDEX_BYTES=0
RAW_COMMAND_COUNT=0
FACT_HOST=$OBSERVED_HOST; [ "$OFFLINE" = no ] || FACT_HOST=
HASH_TOOL=
if has sha256sum; then HASH_TOOL=sha256sum; elif has shasum; then HASH_TOOL=shasum; elif has openssl; then HASH_TOOL=openssl; fi
SLEEP_STEP=1 TICKS=1
if sleep 0.01 2>/dev/null; then SLEEP_STEP=0.1 TICKS=10; fi
TOTAL_BYTES=0 LOG_BYTES=0 SCAN_ENTRIES=0
PROJECTION_COUNT=0 PROJECTION_BYTES=0

event() {
  S94_PROBE=$1 S94_EVENT_STATUS=$2 S94_DETAIL=$3 S94_EVENT_SOURCE=${4:-} S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
  awk -f "$JSON_AWK" -f - >> "$OUT/validation/events.jsonl" <<'AWK'
BEGIN { print "{\"probe\":" s94_string(ENVIRON["S94_PROBE"]) ",\"status\":" jquote(ENVIRON["S94_EVENT_STATUS"]) ",\"outcome\":" jquote(s94_outcome(ENVIRON["S94_EVENT_STATUS"],ENVIRON["S94_DETAIL"])) ",\"diagnostic_class\":" jquote(s94_diagnostic_class(ENVIRON["S94_EVENT_STATUS"],ENVIRON["S94_DETAIL"])) ",\"detail\":" s94_string(ENVIRON["S94_DETAIL"]) ",\"source\":" s94_string(ENVIRON["S94_EVENT_SOURCE"]) ",\"host\":" (host!=""?s94_string(host):"null") ",\"collected_utc\":" jquote(collected_at) "}" }
AWK
}
scalar_fact() {
  sf_domain=$1
  sf_kind=file
  case $4 in /*|operator_prompt) ;; *) sf_kind=command;; esac
  S94_KEY=$2 S94_VALUE=$3 S94_SOURCE=$4 S94_SOURCE_KIND=$sf_kind S94_LOCATOR=$5 S94_STATUS=${6:-confirmed} S94_CLASS=${7:-live_system} S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    awk -v mode=scalar -f "$JSON_AWK" -f "$SYSTEM_AWK" </dev/null > "$S94_PRIVATE/scalar.jsonl"
  append_facts "$OUT/collection/$sf_domain/facts.jsonl" "$S94_PRIVATE/scalar.jsonl"
}
bytes() { wc -c < "$1" 2>/dev/null | tr -d ' '; }
hash_file() {
  HASH=
  case $HASH_TOOL in
    sha256sum) hf=$(sha256sum < "$1" 2>/dev/null) || return 1; HASH=${hf%% *};;
    shasum) hf=$(shasum -a 256 < "$1" 2>/dev/null) || return 1; HASH=${hf%% *};;
    openssl) hf=$(openssl dgst -sha256 < "$1" 2>/dev/null) || return 1; HASH=${hf##* };;
    '') return 0;;
  esac
  [ "${#HASH}" -eq 64 ] || { HASH=; return 1; }
  case $HASH in *[!0-9a-fA-F]*) HASH=; return 1;; esac
}
inventory() {
  inventory_executable=null
  if [ -f "$1" ] && [ ! -L "$1" ]; then
    inventory_executable=false
    [ ! -x "$1" ] || inventory_executable=true
  fi
  if [ -n "${S94_DISCOVERY_OUTCOMES:-}" ]; then
    case $1 in /*) printf 'outcome\t%s\t%s\t%s\t%s\t%s\n' "$1" "$6" "$7" "$3" "$2" >> "$S94_DISCOVERY_OUTCOMES";; esac
  fi
  S94_FILE=$1 S94_BYTES=$2 S94_HASH=$3 S94_RULE=$4 S94_ROLES=$5 S94_FILE_STATUS=$6 S94_REASON=$7 S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED S94_FILE_EXECUTABLE=$inventory_executable \
  S94_DERIVATIVE_HASH=${EXPORTED_HASH:-} S94_DERIVATIVE_SIZE=${EXPORTED_BYTES:-} S94_CONTENT_PATH=${8:-} S94_CONTENT_KIND=${9:-} S94_CONTENT_PARSER=${10:-} S94_FILE_MTIME=${11:-} S94_FILES_REPORT=$OUT/reports/collected-files.txt \
  awk -f "$JSON_AWK" -f - >> "$OUT/evidence/files.jsonl" <<'AWK'
BEGIN {
 n=ENVIRON["S94_BYTES"]; h=ENVIRON["S94_HASH"]; r=ENVIRON["S94_RULE"]; lifecycle=",\"executable_by_collector\":" ENVIRON["S94_FILE_EXECUTABLE"]; mtime=ENVIRON["S94_FILE_MTIME"]
 if(r=="operational_log_inventory")lifecycle=",\"modified_epoch\":" (mtime~/^[0-9]+$/?mtime:"null") ",\"content_read\":false"
 if(r~/^lifecycle_(reference|historical_candidate|payload)$/) {sub(/^lifecycle_/,"",r);lifecycle=",\"lifecycle\":" jquote(r)}
 p=ENVIRON["S94_CONTENT_PATH"]; cs=p!=""?"sanitized_fields":"not_exported"
 content=p!=""?"{\"path\":" s94_string(p) ",\"format\":\"sanitized_projection\",\"original_copy\":false,\"status\":" jquote(ENVIRON["S94_FILE_STATUS"]) "}":"null"
 original="null"; derivative=""
 if(p!="" && ENVIRON["S94_CONTENT_KIND"]=="original") {
   cs="original"; content="null"
   original="{\"path\":" s94_string(p) ",\"format\":\"original\",\"original_copy\":true,\"status\":\"completed\",\"parser\":" jquote(ENVIRON["S94_CONTENT_PARSER"]) "}"
 }
 if(p!="" && ENVIRON["S94_CONTENT_KIND"]=="sanitized") {
   cs="sanitized"; content="null"
   derivative=",\"sanitized_content\":{\"path\":" s94_string(p) ",\"format\":\"sanitized\",\"original_copy\":false,\"status\":\"completed\",\"parser\":" jquote(ENVIRON["S94_CONTENT_PARSER"]) ",\"sha256\":" jquote(ENVIRON["S94_DERIVATIVE_HASH"]) ",\"bytes\":" ENVIRON["S94_DERIVATIVE_SIZE"] "}"
 }
 print "{\"path\":" s94_string(ENVIRON["S94_FILE"]) ",\"bytes\":" (n~/^[0-9]+$/?n:"null") ",\"sha256\":" (length(h)==64?jquote(h):"null") ",\"rule\":" s94_string(ENVIRON["S94_RULE"]) ",\"roles\":" s94_string(ENVIRON["S94_ROLES"]) ",\"status\":" jquote(ENVIRON["S94_FILE_STATUS"]) ",\"outcome\":" jquote(s94_outcome(ENVIRON["S94_FILE_STATUS"],ENVIRON["S94_REASON"])) ",\"diagnostic_class\":" jquote(s94_diagnostic_class(ENVIRON["S94_FILE_STATUS"],ENVIRON["S94_REASON"])) ",\"reason\":" s94_string(ENVIRON["S94_REASON"]) lifecycle ",\"content_status\":" jquote(cs) ",\"collected_content\":" content ",\"original_content\":" original derivative ",\"host\":" (host!=""?jquote(host):"null") ",\"collected_utc\":" jquote(collected_at) "}"
 print (safe(ENVIRON["S94_FILE"])?ENVIRON["S94_FILE"]:"[omitted]") "\t" ENVIRON["S94_FILE_STATUS"] "\t" cs "\t" p "\t" (safe(ENVIRON["S94_REASON"])?ENVIRON["S94_REASON"]:"[omitted]") >> ENVIRON["S94_FILES_REPORT"]
}
AWK
}
export_original_file() {
  # Export only the already bounded snapshot. Never execute the source or its
  # content, and never reopen the installation source while copying it.
  eo_snapshot=$1 eo_relative=$2 eo_parser=$3 eo_source=$4 eo_kind=$5
  eo_cwd=${S94_CAPTURE_CWD:-} eo_probe=${S94_CAPTURE_PROBE:-} eo_status=${S94_CAPTURE_STATUS:-}
  eo_exit_code=${S94_CAPTURE_EXIT_CODE:-} eo_output_file=${S94_CAPTURE_OUTPUT_FILE:-}
  unset S94_CAPTURE_CWD S94_CAPTURE_PROBE S94_CAPTURE_STATUS S94_CAPTURE_EXIT_CODE S94_CAPTURE_OUTPUT_FILE
  EXPORTED_ORIGINAL=
  if ! readable_file "$eo_snapshot" || ! clean_text "$eo_relative"; then
    event original_content partial invalid_original_source "$eo_source"; return 1
  fi
  if [ "$eo_kind" = command ]; then
    # Commands containing many service arguments can exceed a filesystem-path
    # limit. Match the application's decoded-text limit without relaxing paths
    # or any operator/credential validation elsewhere in the collector.
    if [ "${#eo_source}" -gt 8192 ]; then
      event original_content partial command_source_text_limit_8192 "$eo_relative"; return 1
    fi
    if [ -z "$eo_source" ] || printf '%s' "$eo_source" | grep '[[:cntrl:]]' >/dev/null 2>&1; then
      event original_content partial invalid_original_source "$eo_relative"; return 1
    fi
  elif ! clean_text "$eo_source"; then
    event original_content partial invalid_original_source "$eo_source"; return 1
  fi
  case $eo_parser in commercial|order_summary|cfg|properties|response|xml|registry_text|registry_history|registry_xml_history|sid|lsf_license|sas|pam|grid|httpd|postgresql|pg_hba|pg_ident|limits|nsswitch|shell_env|startup|service_control|java_wrapper|none|command:stdout|system:os|system:cpu|system:memory|system:interfaces|system:manufacturer|system:model|sas:runtime|sas:metadata) ;;
    *) event original_content partial unsupported_original_parser "$eo_source"; return 1;;
  esac
  case $eo_kind in
    file)
      if ! absolute_path "$eo_source" || [ "$eo_relative" != "ficheiros$eo_source" ] || ! report_file_allowed "$eo_source" "$eo_parser"; then
        event original_content partial excluded_or_unsafe_original_path "$eo_source"; return 1
      fi;;
    command)
      case $eo_relative in
        gerados/descoberta/observations.tsv|gerados/descoberta/roots.tsv|gerados/descoberta/outcomes.tsv|gerados/descoberta/endpoints.tsv|gerados/descoberta/plan.tsv|gerados/descoberta/entries.nul)
          [ "$eo_parser" = none ] || return 1;;
        gerados/comandos/[0-9][0-9][0-9][0-9][0-9][0-9]-*/stdout.txt)
          [ "$eo_parser" = command:stdout ] || return 1;;
        gerados/comandos/[0-9][0-9][0-9][0-9][0-9][0-9]-*/stderr.txt)
          [ "$eo_parser" = none ] || return 1;;
        gerados/sas-runtime/resultado-[0-9][0-9][0-9][0-9]/*)
          [ "$eo_parser" = sas:runtime ] || return 1
          case ${eo_relative##*/} in runtime-context.csv|runtime-options.csv|runtime-libraries.csv|runtime-status.csv|product-status.log|setinit.log) ;; *) return 1;; esac;;
        gerados/sas-metadata/resultado-[0-9][0-9][0-9][0-9]/*)
          [ "$eo_parser" = sas:metadata ] || return 1
          case ${eo_relative##*/} in metadata-context.csv|metadata-objects.csv|metadata-attributes.csv|metadata-associations.csv|metadata-status.csv) ;; *) return 1;; esac;;
        gerados/registry-[0-9][0-9][0-9][0-9]-current/DeploymentRegistry.txt|gerados/registry-[0-9][0-9][0-9][0-9]-all/DeploymentRegistry.txt)
          case $eo_parser in registry_text|registry_history) ;; *) return 1;; esac;;
        gerados/registry-[0-9][0-9][0-9][0-9]-current/DeploymentRegistry.html|gerados/registry-[0-9][0-9][0-9][0-9]-all/DeploymentRegistry.html|gerados/sas-metadata/stdout.txt|gerados/sas-metadata/stderr.txt|gerados/sas-metadata/batch.log|gerados/sas-runtime/stdout.txt|gerados/sas-runtime/stderr.txt|gerados/sas-runtime/batch.log)
          [ "$eo_parser" = none ] || return 1;;
        *) event original_content partial invalid_generated_path "$eo_source"; return 1;;
      esac;;
    *) event original_content partial invalid_original_source_kind "$eo_source"; return 1;;
  esac
  if [ -n "$eo_cwd" ] && ! absolute_path "$eo_cwd"; then event original_content partial invalid_capture_cwd "$eo_source"; return 1; fi
  if [ -n "$eo_output_file" ] && ! absolute_path "$eo_output_file"; then event original_content partial invalid_capture_output_file "$eo_source"; return 1; fi
  case $eo_probe in *[!A-Za-z0-9_.-]*) event original_content partial invalid_capture_probe "$eo_source"; return 1;; esac
  case $eo_status in ''|completed|partial|failed|not_available|not_applicable) ;; *) event original_content partial invalid_capture_status "$eo_source"; return 1;; esac
  case $eo_exit_code in *[!0-9]*) event original_content partial invalid_capture_exit_code "$eo_source"; return 1;; esac
  # Keep names literally (including spaces and Unicode), while rejecting path
  # aliases, controls and separators incompatible with the package importer.
  if ! S94_ORIGINAL_PATH=$eo_relative awk 'BEGIN {
    p=ENVIRON["S94_ORIGINAL_PATH"]
    if(length(p)>3100 || p~/^[\/]/ || p~/[[:cntrl:]\\]/ || p~/\/\//)exit 1
    n=split(p,a,"/"); for(i=1;i<=n;i++)if(a[i]=="" || a[i]=="." || a[i]==".." || length(a[i])>255)exit 1
    if(a[1]=="gerados" && a[2]=="comandos" && (n!=4 || a[3]~/[^A-Za-z0-9_.-]/))exit 1
    if(a[1]=="gerados" && a[2]~/^sas-/ && a[3]~/^resultado-/ && n!=4)exit 1
  }'; then event original_content partial unsafe_original_output_path "$eo_source"; return 1; fi
  eo_size=$(bytes "$eo_snapshot")
  case $eo_size in ''|*[!0-9]*) event original_content partial original_size_unavailable "$eo_source"; return 1;; esac
  if [ "${ORIGINAL_COUNT:-0}" -ge 20000 ] || [ "$eo_size" -gt "$MAX_FILE_BYTES" ] || [ "$eo_size" -gt 16777216 ] ||
     [ $((${ORIGINAL_BYTES:-0}+eo_size)) -gt "$MAX_TOTAL_BYTES" ] || [ $((${ORIGINAL_BYTES:-0}+eo_size)) -gt 268435456 ]; then
    event original_content partial original_count_or_byte_limit "$eo_source"; return 1
  fi
  # Screen only for confidentiality. Field support is irrelevant to export.
  EXPORTED_KIND=original
  eo_origin_hash= eo_origin_size=
  case $eo_relative in
    gerados/descoberta/entries.nul) ;; # internal path inventory
    *)
      : > "$S94_PRIVATE/changed"
      if ! (ulimit -f 65536 2>/dev/null || :
            S94_CHANGED=$S94_PRIVATE/changed awk -v kind="$eo_parser" -v probe="$eo_probe" -f "$JSON_AWK" \
              -f "${JSON_AWK%/*}/protect_sas94_source.awk" "$eo_snapshot") > "$S94_PRIVATE/screened" 2> "$S94_PRIVATE/screen.err"; then
        event original_content partial confidentiality_screen_failed "$eo_relative"; return 1
      fi
      if [ -s "$S94_PRIVATE/changed" ]; then
        if [ "$eo_kind" != file ] || [ "${eo_parser#system:}" != "$eo_parser" ] || [ -z "$HASH_TOOL" ] || ! hash_file "$eo_snapshot"; then
          event original_content partial sensitive_content_withheld "$eo_relative"; return 1
        fi
        EXPORTED_KIND=sanitized
        eo_origin_hash=$HASH eo_origin_size=$eo_size
        eo_snapshot=$S94_PRIVATE/screened
        eo_size=$(bytes "$eo_snapshot")
        if [ "$eo_size" -gt "$eo_origin_size" ]; then
          event original_content partial derivative_size_limit "$eo_relative"; return 1
        fi
      fi;;
  esac
  if ! hash_file "$eo_snapshot"; then event original_content failed original_hash_failed "$eo_source"; return 1; fi
  eo_hash=$HASH
  EXPORTED_HASH=$eo_hash EXPORTED_BYTES=$eo_size
  # Validate and prepare the metadata record before writing a public payload.
  if ! S94_FROM_HASH=$eo_origin_hash S94_FROM_SIZE=$eo_origin_size S94_ORIGINAL_PATH=$eo_relative S94_ORIGINAL_PARSER=$eo_parser S94_ORIGINAL_SOURCE=$eo_source S94_ORIGINAL_KIND=$eo_kind \
    S94_ORIGINAL_BYTES=$eo_size S94_ORIGINAL_HASH=$eo_hash S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    S94_ORIGINAL_CWD=$eo_cwd S94_ORIGINAL_PROBE=$eo_probe S94_ORIGINAL_STATUS=$eo_status S94_ORIGINAL_EXIT_CODE=$eo_exit_code S94_ORIGINAL_OUTPUT_FILE=$eo_output_file \
      awk -f "$JSON_AWK" -f - > "$S94_PRIVATE/original-entry.jsonl" <<'AWK'
BEGIN {
  p=ENVIRON["S94_ORIGINAL_PATH"]; origin=ENVIRON["S94_ORIGINAL_SOURCE"]; h=ENVIRON["S94_ORIGINAL_HASH"]
  if(!safe(p) || !safe(origin))exit 2
  sha=length(h)==64?jquote(h):"null"
  src=ENVIRON["S94_ORIGINAL_KIND"]=="command"?"\"command\":[" jquote(origin) "]":"\"file\":" jquote(origin)
  cwd=ENVIRON["S94_ORIGINAL_CWD"]; output=ENVIRON["S94_ORIGINAL_OUTPUT_FILE"]
  if((cwd!="" && !safe(cwd)) || (output!="" && !safe(output)))exit 2
  if(cwd!="")src=src ",\"cwd\":" jquote(cwd)
  if(output!="")src=src ",\"output_file\":" jquote(output)
  extra=""
  if(ENVIRON["S94_FROM_HASH"]!="")extra=",\"sanitized_from\":{\"sha256\":" jquote(ENVIRON["S94_FROM_HASH"]) ",\"bytes\":" ENVIRON["S94_FROM_SIZE"] "}"
  probe=ENVIRON["S94_ORIGINAL_PROBE"]; status=ENVIRON["S94_ORIGINAL_STATUS"]; rc=ENVIRON["S94_ORIGINAL_EXIT_CODE"]
  if(probe!="")extra=extra ",\"probe\":" jquote(probe)
  if(status!="")extra=extra ",\"status\":" jquote(status)
  if(rc!="")extra=extra ",\"exit_code\":" (rc+0)
  print "{\"path\":" jquote(p) ",\"bytes\":" (ENVIRON["S94_ORIGINAL_BYTES"]+0) ",\"sha256\":" sha ",\"parser\":" jquote(ENVIRON["S94_ORIGINAL_PARSER"]) ",\"source\":{" src ",\"sha256\":" sha ",\"collected_utc\":" jquote(collected_at) "},\"host\":" (host!=""?jquote(host):"null") extra "}"
}
AWK
  then event original_content partial invalid_original_metadata "$eo_source"; return 1; fi
  eo_index_size=$(bytes "$S94_PRIVATE/original-entry.jsonl")
  if [ $((${ORIGINAL_INDEX_BYTES:-0}+eo_index_size)) -gt 16777216 ]; then event original_content partial original_index_limit "$eo_source"; return 1; fi
  eo_rest=$eo_relative eo_dir=$OUT
  while :; do
    case $eo_rest in */*) eo_part=${eo_rest%%/*}; eo_rest=${eo_rest#*/};; *) break;; esac
    eo_dir=$eo_dir/$eo_part
    if ! absolute_safe "$eo_dir"; then event original_content partial unsafe_original_output_directory "$eo_source"; return 1; fi
    if ! grep -F -x "$eo_dir" "$S94_PRIVATE/original-directories" >/dev/null 2>&1; then
      if [ "${ORIGINAL_DIR_COUNT:-0}" -ge 20000 ]; then event original_content partial original_directory_limit "$eo_source"; return 1; fi
      if [ ! -d "$eo_dir" ] && ! mkdir -m 700 "$eo_dir"; then event original_content failed original_directory_failed "$eo_source"; return 1; fi
      protect_dir "$eo_dir"
      printf '%s\n' "$eo_dir" >> "$S94_PRIVATE/original-directories"
      ORIGINAL_DIR_COUNT=$((${ORIGINAL_DIR_COUNT:-0}+1))
    fi
  done
  eo_destination=$OUT/$eo_relative
  if ! absolute_safe "$eo_destination" || [ -e "$eo_destination" ]; then event original_content partial original_destination_exists_or_unsafe "$eo_source"; return 1; fi
  : > "$eo_destination"; protect_file "$eo_destination"
  if ! cp "$eo_snapshot" "$eo_destination" || [ "$(bytes "$eo_destination")" -ne "$eo_size" ]; then
    rm -f "$eo_destination"; event original_content failed original_copy_failed "$eo_source"; return 1
  fi
  if [ -n "$eo_hash" ]; then
    if ! hash_file "$eo_destination" || [ "$HASH" != "$eo_hash" ]; then
      rm -f "$eo_destination"; event original_content failed original_copy_hash_mismatch "$eo_source"; return 1
    fi
  elif has cmp && ! cmp -s "$eo_snapshot" "$eo_destination"; then
    rm -f "$eo_destination"; event original_content failed original_copy_mismatch "$eo_source"; return 1
  fi
  cat "$S94_PRIVATE/original-entry.jsonl" >> "$OUT/evidence/original-files.jsonl" || fail 'Não foi possível registar os ficheiros originais; pacote não criado.'
  ORIGINAL_COUNT=$((${ORIGINAL_COUNT:-0}+1)); ORIGINAL_BYTES=$((${ORIGINAL_BYTES:-0}+eo_size))
  ORIGINAL_INDEX_BYTES=$((${ORIGINAL_INDEX_BYTES:-0}+eo_index_size))
  EXPORTED_ORIGINAL=$eo_relative
}
export_file_content() {
  EXPORTED_CONTENT=
  # Contents are the parsed, sanitized technical records, never raw source
  # lines (one XML/Shell line may contain both configuration and credentials).
  ef_bytes=$(bytes "$S94_PRIVATE/file-facts.jsonl")
  if [ "$PROJECTION_COUNT" -ge 2000 ] || [ "$ef_bytes" -gt 16777216 ] || [ $((PROJECTION_BYTES+ef_bytes)) -gt "$MAX_TOTAL_BYTES" ] || [ $((PROJECTION_BYTES+ef_bytes)) -gt 67108864 ]; then
    event collected_content partial projection_count_or_byte_limit "$1"; return 1
  fi
  # A parser-status record alone is not evidence that source content was read
  # successfully. Keep its diagnostic in the facts stream without an extract.
  if ! awk 'index($0,"\"key\":\"collection.file_parse\"")==0 && NF {found=1} END {exit !found}' "$S94_PRIVATE/file-facts.jsonl"; then return 0; fi
  PROJECTION_COUNT=$((PROJECTION_COUNT+1))
  ef_name=$(printf '%s' "${1##*/}" | tr -c 'A-Za-z0-9_.-' '_' | awk '{print substr($0,1,80)}')
  ef_relative=evidence/configuration/$(printf '%06d' "$PROJECTION_COUNT")-$ef_name.jsonl
  if ! cp "$S94_PRIVATE/file-facts.jsonl" "$OUT/$ef_relative"; then
    rm -f "$OUT/$ef_relative"; event collected_content failed projection_write_failed "$1"; return 1
  fi
  protect_file "$OUT/$ef_relative"
  PROJECTION_BYTES=$((PROJECTION_BYTES+ef_bytes))
  EXPORTED_CONTENT=$ef_relative
}
append_facts() {
  af_target=$1 af_input=$2
  af_new=$(bytes "$af_input")
  af_records=$(awk 'NF {n++} END {print n+0}' "$af_input")
  if [ $((${STRUCTURED_RECORDS:-0}+af_records)) -gt 500000 ]; then event output partial structured_output_record_limit "${af_target#"$OUT/"}"; return 1; fi
  if [ $((${STRUCTURED_BYTES:-0}+af_new)) -gt 268435456 ]; then event output partial structured_output_total_limit "${af_target#"$OUT/"}"; return 1; fi
  # Keep every source chunk together. Large installations can need several
  # importer-compatible streams; a full first stream must not discard later
  # configuration sources. Cursor files preserve append order across calls.
  af_cursor=
  case $af_target in "$OUT"/collection/*/facts.jsonl)
    af_dir=${af_target%/*}; af_domain=${af_dir##*/}
    af_cursor=$S94_PRIVATE/facts-part-$af_domain
    af_part=1; [ ! -f "$af_cursor" ] || af_part=$(cat "$af_cursor")
    if [ "$af_part" -gt 1 ]; then af_target=$af_dir/facts-$(printf '%04d' "$af_part").jsonl; fi
    if [ "$af_new" -gt 16777216 ]; then event output partial structured_output_file_limit "${af_target#"$OUT/"}"; return 1; fi
  ;; esac
  af_current=0; [ ! -f "$af_target" ] || af_current=$(bytes "$af_target")
  if [ -n "$af_cursor" ] && [ $((af_current+af_new)) -gt 16777216 ]; then
    af_part=$((af_part+1))
    if [ "$af_part" -gt 16 ]; then event output partial structured_output_part_limit "${af_target#"$OUT/"}"; return 1; fi
    af_target=$af_dir/facts-$(printf '%04d' "$af_part").jsonl
    af_current=0
    printf '%s\n' "$af_part" > "$af_cursor"
  fi
  if [ $((af_current+af_new)) -gt 16777216 ]; then event output partial structured_output_file_limit "${af_target#"$OUT/"}"; return 1; fi
  if ! cat "$af_input" >> "$af_target"; then event output failed structured_output_write_failed "${af_target#"$OUT/"}"; return 1; fi
  STRUCTURED_BYTES=$((${STRUCTURED_BYTES:-0}+af_new))
  STRUCTURED_RECORDS=$((${STRUCTURED_RECORDS:-0}+af_records))
}
capture_command_outputs() {
  [ "${FILE_CONTENT:-extracts}" = original ] || return 0
  # Process arguments can contain arbitrary credentials. Only the bounded
  # executable/configuration observations from discovery may leave the host.
  if [ "$rb_name" = discovery_process_arguments ]; then
    event original_content not_applicable process_arguments_private
    return 0
  fi
  # A private counter also remains unique if a caller runs in a subshell.
  cc_counter=0
  if [ -f "$S94_PRIVATE/command-counter" ]; then cc_counter=$(cat "$S94_PRIVATE/command-counter"); fi
  case $cc_counter in ''|*[!0-9]*) event raw_command partial invalid_command_counter; return 1;; esac
  RAW_COMMAND_COUNT=$((cc_counter+1))
  [ "$RAW_COMMAND_COUNT" -le 999999 ] || { event raw_command partial command_count_limit; return 1; }
  printf '%s\n' "$RAW_COMMAND_COUNT" > "$S94_PRIVATE/command-counter"
  cc_folder=gerados/comandos/$(printf '%06d' "$RAW_COMMAND_COUNT")-$rb_name
  for cc_stream in stdout stderr; do
    cc_source=$CMD_OUT cc_parser=command:stdout
    if [ "$cc_stream" = stderr ]; then cc_source=$S94_PRIVATE/command.err; cc_parser=none; fi
    S94_CAPTURE_CWD=$rb_cwd S94_CAPTURE_PROBE=$rb_name S94_CAPTURE_STATUS=$CMD_STATE S94_CAPTURE_EXIT_CODE=$CMD_RC
    if ! export_original_file "$cc_source" "$cc_folder/$cc_stream.txt" "$cc_parser" "$rb_command" command; then
      event raw_command partial command_output_not_exported "$cc_folder/$cc_stream.txt"
    fi
  done
}
capture_identity_output() {
  # The extracts package still needs original identity bytes for the
  # report's source-backed identity gate. Keep only a successful, single hostname
  # line from these two fixed commands, never arbitrary stdout or stderr.
  case $rb_name in hostname|hostname_short|fqdn) ;; *) return 1;; esac
  [ "$CMD_STATE" = completed ] && [ "$CMD_RC" -eq 0 ] || return 1
  if ! awk 'NR!=1 || length($0)<1 || length($0)>253 || $0!~/^[A-Za-z0-9][A-Za-z0-9_.-]*$/ {bad=1}
             END {exit (bad || NR!=1)}' "$CMD_OUT"; then
    event identity_capture partial invalid_hostname_output "$rb_command"; return 1
  fi
  ic_counter=0
  [ ! -f "$S94_PRIVATE/command-counter" ] || ic_counter=$(cat "$S94_PRIVATE/command-counter")
  case $ic_counter in ''|*[!0-9]*) event identity_capture partial invalid_command_counter; return 1;; esac
  ic_counter=$((ic_counter+1))
  [ "$ic_counter" -le 999999 ] || return 1
  printf '%s\n' "$ic_counter" > "$S94_PRIVATE/command-counter"
  ic_path=gerados/comandos/$(printf '%06d' "$ic_counter")-$rb_name/stdout.txt
  S94_CAPTURE_CWD=$rb_cwd S94_CAPTURE_PROBE=$rb_name S94_CAPTURE_STATUS=$CMD_STATE S94_CAPTURE_EXIT_CODE=$CMD_RC
  export_original_file "$CMD_OUT" "$ic_path" command:stdout "$rb_command" command
}
audit_command() {
  # Keep execution metadata in both content modes, without exporting streams.
  # safe() also rejects the loaded Metadata secret if it occurs in a path.
  ca_finished=$(date -u '+%s %Y-%m-%dT%H:%M:%SZ')
  S94_AUDIT_PROBE=$rb_name S94_AUDIT_COMMAND=$rb_command S94_AUDIT_CWD=$rb_cwd \
  S94_AUDIT_STARTED=$rb_started S94_AUDIT_FINISHED=$ca_finished \
  S94_AUDIT_STATE=$CMD_STATE S94_AUDIT_RC=$CMD_RC S94_AUDIT_TIMEOUT=$rb_seconds \
  S94_AUDIT_STDOUT=$(bytes "$CMD_OUT") S94_AUDIT_STDERR=$(bytes "$S94_PRIVATE/command.err") \
    awk -f "$JSON_AWK" -f - "$S94_PRIVATE/command-audit-arguments" > "$S94_PRIVATE/command-audit-entry" <<'AWK' || fail 'Falha no registo dos comandos.'
BEGIN {command=ENVIRON["S94_AUDIT_COMMAND"]; permitted=safe(command)}
{
  # Check original arguments as well as their quoted representation: shell
  # quoting an apostrophe must not evade exact loaded-secret detection.
  if(!safe($0) || tolower($0)~/^--?(password|passwd|pwd|metapass|secret|token|credential)(=|$)/) permitted=0
}
END {
  split(ENVIRON["S94_AUDIT_STARTED"],start," "); split(ENVIRON["S94_AUDIT_FINISHED"],finish," ")
  elapsed="null"
  if(start[1]~/^[0-9]+$/ && finish[1]~/^[0-9]+$/ && finish[1]+0>=start[1]+0) elapsed=finish[1]-start[1]
  print "{\"probe\":" s94_string(ENVIRON["S94_AUDIT_PROBE"]) ",\"command\":" (permitted?s94_string(command):"null") ",\"command_status\":" jquote(permitted?"recorded":"omitted_sensitive_or_invalid") ",\"cwd\":" s94_string(ENVIRON["S94_AUDIT_CWD"]) ",\"started_utc\":" s94_string(start[2]) ",\"finished_utc\":" s94_string(finish[2]) ",\"elapsed_seconds\":" elapsed ",\"time_basis\":\"wall_clock_seconds\",\"timeout_seconds\":" (ENVIRON["S94_AUDIT_TIMEOUT"]+0) ",\"status\":" jquote(ENVIRON["S94_AUDIT_STATE"]) ",\"exit_code\":" (ENVIRON["S94_AUDIT_RC"]+0) ",\"stdout_bytes\":" (ENVIRON["S94_AUDIT_STDOUT"]+0) ",\"stderr_bytes\":" (ENVIRON["S94_AUDIT_STDERR"]+0) "}"
}
AWK
  # Reserve the JSON wrapper and each array separator, not just JSONL bytes.
  ca_bytes=128
  [ ! -f "$S94_PRIVATE/command-audit-bytes" ] || ca_bytes=$(cat "$S94_PRIVATE/command-audit-bytes")
  ca_new=$(bytes "$S94_PRIVATE/command-audit-entry")
  ca_new=$((ca_new+1))
  if [ $((ca_bytes+ca_new)) -gt 16777216 ]; then
    event command_audit partial command_audit_byte_limit
    return
  fi
  cat "$S94_PRIVATE/command-audit-entry" >> "$S94_PRIVATE/command-audit.jsonl" || fail 'Falha no registo dos comandos.'
  printf '%s\n' "$((ca_bytes+ca_new))" > "$S94_PRIVATE/command-audit-bytes"
}
run_bounded() {
  rb_name=$1 rb_seconds=$2; shift 2
  rb_command= rb_separator= rb_cwd=${COMMAND_CWD:-$S94_PRIVATE}
  printf '%s\n' "$@" > "$S94_PRIVATE/command-audit-arguments"
  for rb_argument do rb_command=$rb_command$rb_separator$(registry_quote "$rb_argument"); rb_separator=' '; done
  rb_started=$(date -u '+%s %Y-%m-%dT%H:%M:%SZ')
  CMD_OUT=$S94_PRIVATE/command.out CMD_STATE=not_available CMD_RC=127
  : > "$CMD_OUT"
  : > "$S94_PRIVATE/command.err"
  if ! has "$1"; then
    event "$rb_name" not_available command_missing "$1"
    audit_command
    [ "${FILE_CONTENT:-extracts}" != original ] || capture_command_outputs
    return 0
  fi
  rb_limit=$((rb_seconds*TICKS)); rb_ticks=0
  GROUPED=no
  if has setsid; then GROUPED=yes; fi
  (cd "${COMMAND_CWD:-$S94_PRIVATE}" || exit 126
   ulimit -c 0 2>/dev/null || :; ulimit -f 131072 2>/dev/null || :
   if [ "$GROUPED" = yes ]; then exec setsid "$@"; else exec "$@"; fi
  ) </dev/null > "$CMD_OUT" 2> "$S94_PRIVATE/command.err" &
  CURRENT_PID=$!
  CMD_STATE=completed
  while kill -0 "$CURRENT_PID" 2>/dev/null; do
    rb_ticks=$((rb_ticks+1))
    rb_size=$(bytes "$CMD_OUT"); rb_errsize=$(bytes "$S94_PRIVATE/command.err")
    if [ "${rb_size:-0}" -gt "$MAX_FILE_BYTES" ] || [ "${rb_errsize:-0}" -gt "$MAX_FILE_BYTES" ]; then CMD_STATE=partial; break; fi
    if [ -n "${COMMAND_OUTPUT_DIR:-}" ]; then
      for rb_generated in "$COMMAND_OUTPUT_DIR/DeploymentRegistry.txt" "$COMMAND_OUTPUT_DIR/DeploymentRegistry.html"; do
        if [ -f "$rb_generated" ] && file_size "$rb_generated" && [ "$FSIZE" -gt "$MAX_FILE_BYTES" ]; then CMD_STATE=partial; break; fi
      done
      [ "$CMD_STATE" != partial ] || break
    fi
    if [ "$rb_ticks" -gt "$rb_limit" ]; then CMD_STATE=partial; break; fi
    if [ $((rb_ticks % (TICKS*2))) -eq 0 ] && has du; then
      rb_workspace=$(du -sk "$S94_PRIVATE" 2>/dev/null | awk 'NR==1 && $1~/^[0-9]+$/ {print $1}')
      if [ -n "$rb_workspace" ] && [ "$rb_workspace" -gt 262144 ]; then CMD_STATE=partial; break; fi
    fi
    sleep "$SLEEP_STEP"
  done
  if [ "$CMD_STATE" = partial ]; then stop_child; CMD_RC=124; event "$rb_name" partial timeout_or_output_limit
  else
    wait "$CURRENT_PID" 2>/dev/null; CMD_RC=$?
    if [ "$GROUPED" = yes ]; then
      kill -TERM "-$CURRENT_PID" 2>/dev/null || :
      # The leader may have exited with descendants still alive.
      if kill -0 "-$CURRENT_PID" 2>/dev/null; then sleep 1; kill -KILL "-$CURRENT_PID" 2>/dev/null || :; fi
    fi
    CURRENT_PID=
    if [ "$CMD_RC" -eq 0 ]; then event "$rb_name" completed command_returned_zero
    else CMD_STATE=failed; event "$rb_name" failed "command_exit_$CMD_RC"; fi
  fi
  audit_command
  [ "${FILE_CONTENT:-extracts}" != original ] || capture_command_outputs
}
system_parse() {
  # Raw command outputs and selected system files are interpreted after import.
  [ "${FILE_CONTENT:-extracts}" != original ] || return 0
  sp_mode=$1 sp_domain=$2 sp_file=$3 sp_source=$4
  sp_kind=file; case $sp_source in /*) ;; *) sp_kind=command;; esac
  if S94_SOURCE=$sp_source S94_SOURCE_KIND=$sp_kind S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    awk -v mode="$sp_mode" -f "$JSON_AWK" -f "$SYSTEM_AWK" "$sp_file" > "$S94_PRIVATE/parsed.jsonl" 2> "$S94_PRIVATE/parse.err"; then
    append_facts "$OUT/collection/$sp_domain/facts.jsonl" "$S94_PRIVATE/parsed.jsonl"
  else event "$sp_mode" failed parser_failed "$sp_source"; fi
}
system_file() {
  if [ "${FILE_CONTENT:-extracts}" = original ]; then
    sy_mode=$1 sy_path=$3
    if ! readable_file "$sy_path"; then event "$sy_mode" not_available system_file_unreadable "$sy_path"; return; fi
    grep -F -x "$sy_path" "$S94_PRIVATE/seen" >/dev/null 2>&1 && return
    # /proc and /sys report zero or synthetic sizes. Bound the actual bytes read.
    if ! dd if="$sy_path" of="$S94_PRIVATE/system-input" bs=1024 count=$((MAX_FILE_BYTES/1024+1)) 2> "$S94_PRIVATE/read.err"; then
      event "$sy_mode" failed system_file_read_failed "$sy_path"; return
    fi
    sy_size=$(bytes "$S94_PRIVATE/system-input")
    if [ "$sy_size" -gt "$MAX_FILE_BYTES" ] || [ $((TOTAL_BYTES+sy_size)) -gt "$MAX_TOTAL_BYTES" ]; then
      inventory "$sy_path" "$sy_size" '' "system_$sy_mode" all partial byte_limit_inventory_only; return
    fi
    TOTAL_BYTES=$((TOTAL_BYTES+sy_size))
    hash_file "$S94_PRIVATE/system-input" || { event "$sy_mode" failed system_file_hash_failed "$sy_path"; return; }
    sy_hash=$HASH
    S94_CAPTURE_PROBE=system_$sy_mode S94_CAPTURE_STATUS=completed
    if export_original_file "$S94_PRIVATE/system-input" "ficheiros$sy_path" "system:$sy_mode" "$sy_path" file; then
      printf '%s\n' "$sy_path" >> "$S94_PRIVATE/seen"
      inventory "$sy_path" "$sy_size" "$sy_hash" "system_$sy_mode" all completed original_copy_complete_parse_in_application "$EXPORTED_ORIGINAL" original "system:$sy_mode"
      event "$sy_mode" completed original_system_file_copied "$sy_path"
    else inventory "$sy_path" "$sy_size" "$sy_hash" "system_$sy_mode" all partial original_copy_unavailable; fi
    return
  fi
  if readable_file "$3"; then system_parse "$1" "$2" "$3" "$3"; event "$1" completed read_selected_system_fields "$3"
  else event "$1" not_available system_file_unreadable "$3"; fi
}
collect_linux() {
  if [ "$OFFLINE" = yes ]; then event linux not_applicable offline_files_only; return; fi
  run_bounded hostname "$COMMAND_TIMEOUT" uname -n
  if [ "$FILE_CONTENT" != original ]; then
    capture_identity_output || scalar_fact system system.hostname "$OBSERVED_HOST" 'uname -n' hostname
  fi
  run_bounded hostname_short "$COMMAND_TIMEOUT" hostname -s
  if [ "$FILE_CONTENT" != original ]; then
    capture_identity_output || event identity_capture partial original_short_hostname_unavailable 'hostname -s'
  fi
  if [ "$FILE_CONTENT" = original ]; then
    run_bounded kernel "$COMMAND_TIMEOUT" uname -r
    run_bounded architecture "$COMMAND_TIMEOUT" uname -m
  else
    scalar_fact system system.kernel "$(uname -r)" 'uname -r' kernel
    scalar_fact hardware system.architecture "$(uname -m)" 'uname -m' architecture
  fi
  run_bounded fqdn "$COMMAND_TIMEOUT" hostname -f
  if [ "$FILE_CONTENT" != original ]; then
    if ! capture_identity_output; then
      if [ "$CMD_STATE" = completed ]; then scalar_fact system system.fqdn "$(cat "$CMD_OUT")" 'hostname -f' fqdn; else scalar_fact system system.fqdn '' 'hostname -f' fqdn not_found; fi
    fi
  fi
  if readable_file /etc/os-release; then system_file os system /etc/os-release; else system_file os system /usr/lib/os-release; fi
  system_file cpu hardware /proc/cpuinfo
  run_bounded cpu_platform "$COMMAND_TIMEOUT" lscpu
  if [ "$CMD_STATE" = completed ]; then system_parse lscpu hardware "$CMD_OUT" lscpu; fi
  system_file memory hardware /proc/meminfo
  for dmi in sys_vendor product_name; do
    dp=/sys/devices/virtual/dmi/id/$dmi
    case $dmi in sys_vendor) dk=manufacturer;; *) dk=model;; esac
    if [ "$FILE_CONTENT" = original ]; then system_file "$dk" hardware "$dp"
    elif readable_file "$dp"; then scalar_fact hardware system.$dk "$(cat "$dp")" "$dp" whole_file; else scalar_fact hardware system.$dk '' "$dp" whole_file not_found; fi
  done
  run_bounded filesystems "$COMMAND_TIMEOUT" df -P -T -k
  if [ "$CMD_STATE" != completed ]; then run_bounded filesystems_posix "$COMMAND_TIMEOUT" df -P -k; fi
  [ "$CMD_STATE" != completed ] || system_parse df hardware "$CMD_OUT" 'df POSIX blocks; filesystem type when supported'
  run_bounded addresses "$COMMAND_TIMEOUT" ip -o address show
  addr_state=$CMD_STATE; cp "$CMD_OUT" "$S94_PRIVATE/ip-addresses"
  run_bounded network_links "$COMMAND_TIMEOUT" ip -o link show
  cp "$CMD_OUT" "$S94_PRIVATE/ip-links"
  S94_LINKS_FILE=$S94_PRIVATE/ip-links; export S94_LINKS_FILE
  if [ "$addr_state" = completed ]; then system_parse ip network "$S94_PRIVATE/ip-addresses" 'ip -o address show; ip -o link show for MAC/state'; else system_file interfaces network /proc/net/dev; fi
  unset S94_LINKS_FILE
  run_bounded processes "$COMMAND_TIMEOUT" ps -eo pid=,ppid=,user=,comm=
  : > "$S94_PRIVATE/configured-accounts"
  printf '%s\n' "$OS_ACCOUNTS" | tr ',' '\n' > "$S94_PRIVATE/accounts"
  if [ "$CMD_STATE" = completed ]; then
    cp "$CMD_OUT" "$S94_PRIVATE/process-list"
    : > "$S94_PRIVATE/process-links"
    if has readlink; then
      awk '$1~/^[0-9]+$/ && tolower($4)~/(sas|java|httpd|postgres|lim$|res$|mbatchd|mbschd|sbatchd|jfd)/ {if(n++<4096) print $1}' "$CMD_OUT" > "$S94_PRIVATE/process-ids"
      while IFS= read -r cp_pid; do
        [ -r "/proc/$cp_pid/exe" ] || continue
        if [ "$FILE_CONTENT" = original ]; then
          run_bounded process_executable "$COMMAND_TIMEOUT" readlink "/proc/$cp_pid/exe"
          [ "$CMD_STATE" = completed ] || continue
          cp_exe=$(cat "$CMD_OUT")
        else cp_exe=$(readlink "/proc/$cp_pid/exe" 2>/dev/null) || continue; fi
        printf '%s\t%s\n' "$cp_pid" "$cp_exe" >> "$S94_PRIVATE/process-links"
      done < "$S94_PRIVATE/process-ids"
    else event process_executables not_available readlink_missing; fi
    S94_PROCESS_LINKS=$S94_PRIVATE/process-links; export S94_PROCESS_LINKS
    system_parse processes services "$S94_PRIVATE/process-list" 'ps -eo pid,ppid,user,comm'
    unset S94_PROCESS_LINKS
    awk 'tolower($4)~/(sas|java|httpd|postgres|lim$|res$|mbatchd|mbschd|sbatchd|jfd)/ && $3~/^[A-Za-z_][A-Za-z0-9_.@-]*[$]?$/ {a[$3]=1} END {n=0; for(u in a) if(n++<32) print u}' "$S94_PRIVATE/process-list" >> "$S94_PRIVATE/accounts"
  fi
  : > "$S94_PRIVATE/services"
  run_bounded service_units "$COMMAND_TIMEOUT" systemctl list-unit-files --type=service --no-pager --no-legend
  if [ "$CMD_STATE" = completed ]; then awk '$1~/^[A-Za-z0-9_.@:-]+[.]service$/ && tolower($1)~/(sas|lsf|(^|[-_.])(lim|res|mbatchd|sbatchd)([-_.]|$))/ {if(n++<64) print $1}' "$CMD_OUT" >> "$S94_PRIVATE/services"; fi
  run_bounded loaded_service_units "$COMMAND_TIMEOUT" systemctl list-units --all --type=service --no-pager --no-legend --plain
  if [ "$CMD_STATE" = completed ]; then awk '$1~/^[A-Za-z0-9_.@:-]+[.]service$/ && tolower($1)~/(sas|lsf|(^|[-_.])(lim|res|mbatchd|sbatchd)([-_.]|$))/ {if(n++<64) print $1}' "$CMD_OUT" >> "$S94_PRIVATE/services"; fi
  sort -u "$S94_PRIVATE/services" | sed -n '1,64p' > "$S94_PRIVATE/service-selection"
  while IFS= read -r cs; do
    run_bounded service "$COMMAND_TIMEOUT" systemctl show "$cs" --no-pager --property=Id,ActiveState,SubState,UnitFileState,User,Group,FragmentPath,Requires,Wants,After,ExecStart
    [ "$CMD_STATE" != completed ] || account_candidates unit "$CMD_OUT" unit
    [ "$CMD_STATE" != completed ] || system_parse service services "$CMD_OUT" "systemctl show $cs selected_properties"
  done < "$S94_PRIVATE/service-selection"
}

# Candidate selection only. Read literal fields from authorised snapshots.
# Group selectors, directory paths and command expressions are never logins.
account_candidates() {
  [ "$OFFLINE" = no ] || return 0
  case $1 in
    */lsf.cluster.*) ac_kind=cluster;;
    */js.conf) ac_kind=manager;;
    */lsf.conf) ac_kind=lsf;;
    */Utilities/grdcsasgsub.configuration.properties) ac_kind=grid;;
    */Utilities/citationweb.configuration.properties) ac_kind=web;;
    unit) ac_kind=unit;;
    */*.sh) case $3 in service_control|startup|shell_env) ac_kind=script;; *) return;; esac;;
    *) return;;
  esac
  awk -v kind="$ac_kind" -f "$JSON_AWK" -f - "$2" >> "$S94_PRIVATE/configured-accounts" <<'AWK'
{
  sub(/[ \t]*#.*/, ""); sub(/^[ \t]+/, ""); sub(/[ \t\r]+$/, "")
  if (kind=="cluster" && tolower($0) ~ /^(begin|end)[ \t]+clusteradmins$/) {admins=tolower($1)=="begin"; next}
  if (!index($0,"=")) next
  key=substr($0,1,index($0,"=")-1); sub(/[ \t]+$/, "", key)
  if (kind=="script") sub(/^export[ \t]+/,"",key)
  if (!((kind=="manager" && key=="JS_ADMINS") ||
        (kind=="cluster" && admins && tolower(key)=="administrators") ||
        (kind=="lsf" && key=="LSF_ADMIN") ||
        (kind=="unit" && key=="User") ||
        (kind=="grid" && key=="client.grdcsasgsub.metadata.user") ||
        (kind=="web" && key=="wrs.lsf.login.userid") ||
        (kind=="script" && key~/^(RUN_AS|RUN_AS_USER|SAS_USER|SAS_RUN_AS_USER|SAS_INSTALL_USER)$/))) next
  sub(/^[^=]*=[ \t]*/, "")
  if (/^"[^"]+"$/ || /^\047[^\047]+\047$/) $0=substr($0,2,length($0)-2)
  if (length($0)>2048 || !safe($0)) next
  n=split($0,users,/[, \t]+/)
  if (n>1 && kind!="cluster" && kind!="manager") next
  for(i=1;i<=n && i<=32;i++) {
    user=users[i]
    if (length(user)<=64 && user~/^[A-Za-z_][A-Za-z0-9_.-]*[$]?$/ &&
        tolower(user)!~/^(default|all|none|null|redacted|withheld|undefined)$/ && !seen[user]++ && count++<32) print user
  }
}
AWK
}

collect_accounts() {
  [ "$OFFLINE" = no ] || return 0
  if [ -f "$S94_PRIVATE/resources/hints" ]; then
    resource_unique installer "$S94_PRIVATE/resources/hints" | awk '/^[A-Za-z_][A-Za-z0-9_.-]*$/ && length<=64' >> "$S94_PRIVATE/configured-accounts"
  fi
  printf '%s\n' "$OS_ACCOUNTS" | tr ',' '\n' > "$S94_PRIVATE/selected-accounts"
  awk 'NF && !seen[$0]++ && n++<32' "$S94_PRIVATE/selected-accounts" "$S94_PRIVATE/configured-accounts" "$S94_PRIVATE/accounts" > "$S94_PRIVATE/accounts.unique"
  if awk 'NF && !seen[$0]++ && ++n>32 {exit 1}' "$S94_PRIVATE/accounts" "$S94_PRIVATE/configured-accounts"; then :
  else event os_accounts partial account_limit_reached; fi
  os_candidates=$(awk 'FILENAME==ARGV[1] {candidate[$0]=1;next} $0 in candidate {printf "%s%s",sep,$0;sep=","}' \
    "$S94_PRIVATE/configured-accounts" "$S94_PRIVATE/accounts.unique")
  if [ -n "$os_candidates" ]; then
    scalar_fact services collection.os_identity_candidates "$os_candidates" 'selected configuration and service user references' \
      'Candidate names only. Require independent local id observations.' confirmed collection_execution
  fi
  scalar_fact services report.os_accounts "$OS_ACCOUNTS" operator_prompt 'OS account selection for report section 6.2; defaults are query targets, not account-existence claims' confirmed manual_user
  : > "$S94_PRIVATE/passwd.selected"
  : > "$S94_PRIVATE/group-ids"
  os_started=$(date +%s)
  while IFS= read -r ca; do
    os_now=$(date +%s)
    if [ "$((os_now-os_started))" -ge 60 ]; then event os_accounts partial time_budget_reached; break; fi
    # Additional candidates need only numeric identity and membership queries.
    if grep -F -x "$ca" "$S94_PRIVATE/accounts" >/dev/null 2>&1; then
      run_bounded os_account "$COMMAND_TIMEOUT" getent passwd "$ca"
      [ "$CMD_STATE" != completed ] || cat "$CMD_OUT" >> "$S94_PRIVATE/passwd.selected"
    fi
    printf 'account\t%s\n' "$ca" > "$S94_PRIVATE/account-groups"
    os_complete=yes
    run_bounded os_account_uid "$COMMAND_TIMEOUT" id -u "$ca"
    if [ "$CMD_STATE" = completed ]; then printf 'uid\t%s\n' "$(cat "$CMD_OUT")" >> "$S94_PRIVATE/account-groups"; else os_complete=no; fi
    run_bounded os_account_primary_group "$COMMAND_TIMEOUT" id -g "$ca"
    if [ "$CMD_STATE" = completed ]; then printf 'primary_gid\t%s\n' "$(cat "$CMD_OUT")" >> "$S94_PRIVATE/account-groups"; else os_complete=no; fi
    run_bounded os_account_all_groups "$COMMAND_TIMEOUT" id -G "$ca"
    if [ "$CMD_STATE" = completed ]; then
      printf 'group_ids\t' >> "$S94_PRIVATE/account-groups"
      tr '\n\t' '  ' < "$CMD_OUT" >> "$S94_PRIVATE/account-groups"
      printf '\n' >> "$S94_PRIVATE/account-groups"
    else os_complete=no; fi
    printf 'complete\t%s\n' "$os_complete" >> "$S94_PRIVATE/account-groups"
    system_parse account_groups services "$S94_PRIVATE/account-groups" "id -u $ca; id -g $ca; id -G $ca"
    awk -F '\t' '$1=="primary_gid" && $2~/^[0-9]+$/ {print $2} $1=="group_ids" {n=split($2,a," ");for(i=1;i<=n && i<=256;i++) if(a[i]~/^[0-9]+$/) print a[i]}' "$S94_PRIVATE/account-groups" >> "$S94_PRIVATE/group-ids"
  done < "$S94_PRIVATE/accounts.unique"
  system_parse passwd services "$S94_PRIVATE/passwd.selected" 'getent passwd selected_accounts'
  awk -F: '$4~/^[0-9]+$/ {print $4}' "$S94_PRIVATE/passwd.selected" >> "$S94_PRIVATE/group-ids"
  sort -u "$S94_PRIVATE/group-ids" > "$S94_PRIVATE/all-group-ids"
  if [ "$(wc -l < "$S94_PRIVATE/all-group-ids")" -gt 256 ]; then event os_groups partial group_limit_reached; fi
  sed -n '1,256p' "$S94_PRIVATE/all-group-ids" > "$S94_PRIVATE/groups"
  : > "$S94_PRIVATE/group.selected"
  while IFS= read -r cg; do
    os_now=$(date +%s)
    if [ "$((os_now-os_started))" -ge 60 ]; then event os_group_names partial time_budget_reached; break; fi
    run_bounded os_group "$COMMAND_TIMEOUT" getent group "$cg"
    [ "$CMD_STATE" != completed ] || cat "$CMD_OUT" >> "$S94_PRIVATE/group.selected"
  done < "$S94_PRIVATE/groups"
  system_parse group services "$S94_PRIVATE/group.selected" 'getent group selected_numeric_gids'
}

file_size() {
  # ls -ln is POSIX; inspect metadata instead of reading a huge log just to size it.
  FSIZE=$(LC_ALL=C ls -ldn "$1" 2>/dev/null | awk 'NR==1 && $5~/^[0-9]+$/ {print $5}')
  case $FSIZE in ''|*[!0-9]*) return 1;; esac
}
registry_quote() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }
registry_result() {
  event "viewregistry_$rg_scope" "$rg_state" "$rg_detail" "$rg_home"
  S94_SOURCE=$rg_command S94_SOURCE_KIND=command S94_SOURCE_SHA=$rg_output_hash S94_HOST=$FACT_HOST S94_COLLECTED_AT=$rg_time \
  S94_RG_HOME=$rg_home S94_RG_SCOPE=$rg_scope S94_RG_STATE=$rg_state S94_RG_DETAIL=$rg_detail \
  S94_RG_JAVA=$rg_java S94_RG_JAR=$rg_jar S94_RG_JAR_HASH=$rg_jar_hash S94_RG_XML=$rg_xml S94_RG_XML_HASH=$rg_xml_hash \
  S94_RG_OUTPUT_HASH=$rg_output_hash S94_RG_OUTPUT_BYTES=$rg_output_bytes S94_RG_RC=$rg_rc \
    awk -f "$JSON_AWK" -f - > "$S94_PRIVATE/registry-result.jsonl" <<'AWK'
function field(key,env) {return jquote(key) ":" s94_string(ENVIRON[env])}
BEGIN {
  obj="{" field("sas_home","S94_RG_HOME") "," field("scope","S94_RG_SCOPE") "," field("status","S94_RG_STATE") "," field("detail","S94_RG_DETAIL") "," field("java","S94_RG_JAVA") "," field("jar","S94_RG_JAR") "," field("jar_sha256","S94_RG_JAR_HASH") "," field("registry","S94_RG_XML") "," field("registry_sha256","S94_RG_XML_HASH") "," field("output_sha256","S94_RG_OUTPUT_HASH") ",\"generated_at\":" jquote(collected_at)
  n=ENVIRON["S94_RG_OUTPUT_BYTES"]; obj=obj ",\"output_bytes\":" (n~/^[0-9]+$/?n:"null")
  n=ENVIRON["S94_RG_RC"]; obj=obj ",\"exit_code\":" (n~/^[0-9]+$/?n:"null") "}"
  emit("sas.registry_generation",obj,ENVIRON["S94_RG_STATE"]=="completed"?"confirmed":"inferred","collection_execution","ViewRegistry generation; version inventory is not proof of running software",0)
}
AWK
  append_facts "$OUT/collection/sas_installation/facts.jsonl" "$S94_PRIVATE/registry-result.jsonl"
  # The copied raw files or parsed fields are now in the package. Do not let
  # vendor HTML accumulate in private storage across scopes/installation roots.
  rm -rf "$rg_out"
}
registry_generate() {
  rg_scope=$1
  rg_state=not_available rg_detail=registry_inputs_unavailable rg_rc= rg_output_hash= rg_output_bytes= rg_jar_hash= rg_xml_hash=
  rg_time=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  rg_out=$S94_PRIVATE/viewregistry-$rg_index-$rg_scope
  rg_command="cd $(registry_quote "$rg_dir") && $(registry_quote "$rg_java") $(registry_quote "-Djava.io.tmpdir=$rg_out") $(registry_quote "-Duser.home=$rg_out") -XX:-UsePerfData $(registry_quote "-XX:ErrorFile=$rg_out/hs_err_pid%p.log") -jar $(registry_quote "$rg_jar")"
  [ "$rg_scope" != all ] || rg_command="$rg_command -all"
  rg_command="$rg_command -out $(registry_quote "$rg_out")"
  if ! readable_dir "$rg_dir" || ! readable_file "$rg_jar" || ! readable_file "$rg_xml"; then registry_result; return; fi
  if ! readable_executable "$rg_java"; then rg_detail=registry_java_unavailable; registry_result; return; fi
  for rg_input in "$rg_jar" "$rg_xml"; do
    if ! file_size "$rg_input" || [ "$FSIZE" -gt "$MAX_FILE_BYTES" ]; then rg_state=partial; rg_detail=registry_input_byte_limit; registry_result; return; fi
    if ! hash_file "$rg_input"; then rg_state=partial; rg_detail=registry_input_hash_failed; registry_result; return; fi
    case $rg_input in "$rg_jar") rg_jar_hash=$HASH;; *) rg_xml_hash=$HASH;; esac
  done
  if ! mkdir -m 700 "$rg_out"; then rg_state=failed; rg_detail=registry_output_directory_failed; registry_result; return; fi
  # TMPDIR alone does not control java.io.tmpdir or HotSpot perfdata. Keep
  # auxiliary JVM files private as well as the explicit ViewRegistry output.
  set -- "$rg_java" "-Djava.io.tmpdir=$rg_out" "-Duser.home=$rg_out" -XX:-UsePerfData "-XX:ErrorFile=$rg_out/hs_err_pid%p.log" -jar "$rg_jar"
  [ "$rg_scope" != all ] || set -- "$@" -all
  set -- "$@" -out "$rg_out"
  COMMAND_CWD=$rg_dir
  COMMAND_OUTPUT_DIR=$rg_out
  run_bounded "viewregistry_${rg_scope}_command" "$REGISTRY_TIMEOUT" env -i PATH="$PATH" HOME="${HOME:-/}" LC_ALL=C TMPDIR="$rg_out" "$@"
  COMMAND_CWD=
  COMMAND_OUTPUT_DIR=
  rg_state=$CMD_STATE rg_rc=$CMD_RC
  if [ "${FILE_CONTENT:-original}" = original ]; then
    # Preserve every available vendor output even when the command failed or
    # returned an empty/partial result. Content validation belongs to the app.
    rg_detail=registry_generated_original_pending_application_parse
    if [ "$rg_state" != completed ]; then
      rg_detail=command_exit_$rg_rc
      [ "$rg_state" != partial ] || rg_detail=timeout_or_output_limit
    fi
    for rg_input in "$rg_jar" "$rg_xml"; do
      hash_file "$rg_input" || HASH=changed
      rg_expected=$rg_xml_hash; [ "$rg_input" != "$rg_jar" ] || rg_expected=$rg_jar_hash
      if [ "$HASH" != "$rg_expected" ] && [ "$rg_state" = completed ]; then rg_state=partial; rg_detail=registry_input_changed; fi
    done
    for rg_name in DeploymentRegistry.txt DeploymentRegistry.html; do
      rg_output=$rg_out/$rg_name
      if ! readable_file "$rg_output"; then
        if [ "$rg_name" = DeploymentRegistry.txt ] && [ "$rg_state" = completed ]; then rg_state=partial; rg_detail=registry_output_missing_or_empty; fi
        continue
      fi
      rg_mode=none
      if [ "$rg_name" = DeploymentRegistry.txt ]; then
        rg_mode=registry_text; [ "$rg_scope" != all ] || rg_mode=registry_history
        rg_output_bytes=$(bytes "$rg_output")
        hash_file "$rg_output" || HASH=
        rg_output_hash=$HASH
        if [ "$rg_output_bytes" -eq 0 ] && [ "$rg_state" = completed ]; then rg_state=partial; rg_detail=registry_output_missing_or_empty; fi
      fi
      rg_relative=gerados/registry-$(printf '%04d' "$rg_index")-$rg_scope/$rg_name
      S94_CAPTURE_CWD=$rg_dir S94_CAPTURE_PROBE=viewregistry_${rg_scope}_command S94_CAPTURE_STATUS=$rg_state S94_CAPTURE_EXIT_CODE=$rg_rc S94_CAPTURE_OUTPUT_FILE=$rg_output
      if ! export_original_file "$rg_output" "$rg_relative" "$rg_mode" "$rg_command" command; then
        [ "$rg_state" != completed ] || rg_state=partial
        rg_detail=registry_original_export_failed
      fi
    done
    registry_result; return
  fi
  if [ "$rg_state" != completed ]; then
    rg_detail=command_exit_$rg_rc
    [ "$rg_state" != partial ] || rg_detail=timeout_or_output_limit
    registry_result; return
  fi
  # Each invocation owns a new empty output directory: a successful exit alone
  # cannot accidentally validate an older DeploymentRegistry.txt in SASHome.
  rg_output=$rg_out/DeploymentRegistry.txt
  if ! readable_file "$rg_output" || ! file_size "$rg_output" || [ "$FSIZE" -eq 0 ]; then
    rg_state=partial; rg_detail=registry_output_missing_or_empty; registry_result; return
  fi
  if [ "$FSIZE" -gt "$MAX_FILE_BYTES" ] || [ $((TOTAL_BYTES+FSIZE)) -gt "$MAX_TOTAL_BYTES" ]; then
    rg_state=partial; rg_detail=registry_output_byte_limit; registry_result; return
  fi
  rg_output_bytes=$FSIZE
  if ! dd if="$rg_output" of="$S94_PRIVATE/registry-input" bs=1024 count=$((MAX_FILE_BYTES/1024+1)) 2> "$S94_PRIVATE/read.err" ||
     [ "$(bytes "$S94_PRIVATE/registry-input")" -ne "$rg_output_bytes" ]; then
    rg_state=partial; rg_detail=registry_output_changed_or_unreadable; registry_result; return
  fi
  TOTAL_BYTES=$((TOTAL_BYTES+rg_output_bytes))
  if ! hash_file "$S94_PRIVATE/registry-input"; then rg_state=partial; rg_detail=registry_output_hash_failed; registry_result; return; fi
  rg_output_hash=$HASH
  for rg_input in "$rg_jar" "$rg_xml"; do
    hash_file "$rg_input" || HASH=changed
    rg_expected=$rg_xml_hash; [ "$rg_input" != "$rg_jar" ] || rg_expected=$rg_jar_hash
    if [ "$HASH" != "$rg_expected" ]; then rg_state=partial; rg_detail=registry_input_changed; registry_result; return; fi
  done
  rg_mode=registry_text; [ "$rg_scope" != all ] || rg_mode=registry_history
  if ! (ulimit -f 16384 2>/dev/null || :; S94_SOURCE=$rg_command S94_SOURCE_KIND=command S94_SOURCE_SHA=$rg_output_hash S94_HOST=$FACT_HOST S94_COLLECTED_AT=$rg_time \
    awk -v mode="$rg_mode" -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/registry-input") > "$S94_PRIVATE/registry-facts.jsonl" 2> "$S94_PRIVATE/parse.err"; then
    rg_state=partial; rg_detail=registry_output_invalid; registry_result; return
  fi
  if ! awk 'index($0,"\"key\":\"sas.products\"") || index($0,"\"key\":\"sas.registry_history.products\"") {found=1} END {exit !found}' "$S94_PRIVATE/registry-facts.jsonl"; then
    rg_state=partial; rg_detail=registry_output_no_products; registry_result; return
  fi
  rg_detail=registry_generated
  if ! awk 'index($0,"\"key\":\"collection.file_parse\"") && index($0,"\"status\":\"completed\"") {ok=1} END {exit !ok}' "$S94_PRIVATE/registry-facts.jsonl"; then
    rg_state=partial; rg_detail=registry_parse_incomplete
  fi
  if ! append_facts "$OUT/collection/sas_installation/facts.jsonl" "$S94_PRIVATE/registry-facts.jsonl"; then rg_state=partial; rg_detail=structured_output_limit; fi
  registry_result
}
collect_registry() {
  if [ "$OFFLINE" = yes ]; then event viewregistry not_applicable offline_files_only; return; fi
  # Repeated roots are common in mixed-tier installations. Run exactly once
  # per scope per recognized home, never from a generic JAR search.
  printf '%s\n' "$SAS_HOMES" "$ADDITIONAL_ROOTS" > "$S94_PRIVATE/registry-home-candidates"
  if [ -f "$S94_PRIVATE/discovery-roots" ]; then
    awk -F '\t' '$1=="sas_home" {print $2}' "$S94_PRIVATE/discovery-roots" >> "$S94_PRIVATE/registry-home-candidates"
  fi
  awk 'NF {sub(/\/+$/,"",$0); if(!seen[$0]++)print}' "$S94_PRIVATE/registry-home-candidates" > "$S94_PRIVATE/registry-homes"
  rg_index=0
  while IFS= read -r rg_home; do
    sas_home_directory "$rg_home" || continue
    rg_index=$((rg_index+1))
    [ "$rg_index" -le 64 ] || { event viewregistry partial registry_home_limit; break; }
    rg_dir=$rg_home/deploymntreg
    rg_java=$rg_home/SASPrivateJavaRuntimeEnvironment/9.4/jre/bin/java
    rg_jar=$rg_dir/sas.tools.viewregistry.jar
    rg_xml=$rg_dir/registry.xml
    registry_generate current
    registry_generate all
  done < "$S94_PRIVATE/registry-homes"
  [ "$rg_index" -gt 0 ] || event viewregistry not_available registry_home_unavailable
}
reference_source_override() {
  # Explicit source choices and observed runtime references take precedence
  # over a schema/location classification of vendor reference material.
  case $2 in explicit_*) return 0;; esac
  [ "$1" != "${PLAN:-}" ] || return 0
  # Runtime executable/working-directory discovery also adds "additional"
  # catalog views. Only the separately saved operator choices authorize a
  # recursive source override; a service working at Lev1 does not select every
  # vendor resource below the level as active configuration.
  if [ -f "$S94_PRIVATE/discovery-additional-roots" ]; then
    while IFS= read -r px_root; do
      while [ "${px_root%/}" != "$px_root" ]; do px_root=${px_root%/}; done
      [ -n "$px_root" ] || continue
      case $1 in "$px_root"|"$px_root"/*) return 0;; esac
    done < "$S94_PRIVATE/discovery-additional-roots"
  fi
  discovery_has_runtime_reference "$1" && return 0
  # A directly observed runtime source directory still protects its immediate
  # files. Do not inherit this exception recursively from an ancestor root.
  [ -f "$S94_PRIVATE/discovery-observations" ] || return 1
  S94_REFERENCE_PARENT=${1%/*} awk -F '\t' '
    $1=="link" && ($3=="process" || $3=="service") && $5=="command" {
      p=$2; sub(/\/+$/,"",p)
      if(p!="" && p==ENVIRON["S94_REFERENCE_PARENT"]) found=1
    }
    END {exit !found}' "$S94_PRIVATE/discovery-observations"
}
collect_startup_guard_observations() {
  # Reuse the bounded source grammar only to choose metadata probes. The source
  # is never executed, and no PID, log or target-file content is read here.
  [ "$OFFLINE" = no ] || return
  : > "$S94_PRIVATE/startup-guards.tsv"
  if ! (ulimit -f 1024 2>/dev/null || :; S94_SOURCE=$pf_path S94_SOURCE_SHA=$pf_hash S94_SOURCE_BYTES=$pf_read S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    S94_STARTUP_GUARDS=$S94_PRIVATE/startup-guards.tsv \
    awk -v mode=startup -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/input" > /dev/null) 2> "$S94_PRIVATE/startup-guards.err"; then
    event startup_guards partial candidate_projection_failed "$pf_path"; return
  fi
  while IFS="$(printf '\t')" read -r sg_line sg_test sg_negated sg_target; do
    case $sg_line in ''|*[!0-9]*) continue;; esac
    case $sg_test in -x|-r|-d|-f) ;; *) continue;; esac
    case $sg_negated in true|false) ;; *) continue;; esac
    sg_checked=true sg_absent=false sg_cursor=$sg_target
    while :; do
      if [ -L "$sg_cursor" ]; then sg_checked=false; break; fi
      if [ -e "$sg_cursor" ]; then
        if [ "$sg_cursor" != "$sg_target" ] && { [ ! -d "$sg_cursor" ] || [ ! -x "$sg_cursor" ] || [ ! -r "$sg_cursor" ]; }; then
          sg_checked=false; break
        fi
      else sg_absent=true
      fi
      [ "$sg_cursor" != / ] || break
      sg_cursor=${sg_cursor%/*}; [ -n "$sg_cursor" ] || sg_cursor=/
    done
    if [ "$sg_checked" != true ]; then
      event startup_guard partial inaccessible_or_symlinked_path "$pf_path"; continue
    fi
    sg_result=false
    case $sg_test in
      -x) [ ! -x "$sg_target" ] || sg_result=true;;
      -r) [ ! -r "$sg_target" ] || sg_result=true;;
      -d) [ ! -d "$sg_target" ] || sg_result=true;;
      -f) [ ! -f "$sg_target" ] || sg_result=true;;
    esac
    S94_SOURCE=$pf_path S94_SOURCE_SHA=$pf_hash S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
      S94_GUARD_LINE=$sg_line S94_GUARD_TEST=$sg_test S94_GUARD_NEGATED=$sg_negated S94_GUARD_TARGET=$sg_target \
      S94_GUARD_RESULT=$sg_result S94_GUARD_ABSENT=$sg_absent \
      awk -f "$JSON_AWK" -f - > "$S94_PRIVATE/startup-guard.jsonl" <<'AWK'
BEGIN {
 p=ENVIRON["S94_GUARD_TARGET"]
 if(!safe(p))exit 1
 emit("sas.startup.guard_observation", "{\"schema\":\"startup-guard-observation-v1\",\"path\":" jquote(p) ",\"test\":" jquote(ENVIRON["S94_GUARD_TEST"]) ",\"negated\":" ENVIRON["S94_GUARD_NEGATED"] ",\"test_result\":" ENVIRON["S94_GUARD_RESULT"] ",\"absence_verified\":" ENVIRON["S94_GUARD_ABSENT"] ",\"parent_chain_searchable\":true,\"symlink_free\":true,\"probe_completed\":true,\"observer\":\"collector_account\",\"content_read\":false}", "confirmed", "filesystem_observation", "Exact controller guard; filesystem metadata only; source not executed", ENVIRON["S94_GUARD_LINE"]+0)
}
AWK
    if [ "$?" -ne 0 ] || ! append_facts "$OUT/collection/services/facts.jsonl" "$S94_PRIVATE/startup-guard.jsonl"; then
      event startup_guard partial observation_output_unavailable "$pf_path"
    fi
  done < "$S94_PRIVATE/startup-guards.tsv"
}

# A private metadata fingerprint brackets the captured wrapper bytes. Parent
# directory identity/mode is relevant; unrelated directory mtimes are not.
service_delegate_fingerprint() {
  case $1 in */bundles/*|*[[:space:]]*) return 1;; esac
  case $1 in */SASEnvironmentManager/agent-*/bin/hq-agent.sh) ;; *) return 1;; esac
  has stat && absolute_safe "$1" && [ -f "$1" ] && [ -r "$1" ] || return 1
  sf_meta=$(stat -c '%d:%i:%f:%u:%g:%s:%y:%z' -- "$1" 2>/dev/null) || return 1
  [ -n "$sf_meta" ] || return 1
  printf 'file\t%s\n' "$sf_meta"
  sf_parent=${1%/*}
  while :; do
    [ -d "$sf_parent" ] && [ -x "$sf_parent" ] && [ ! -L "$sf_parent" ] || return 1
    sf_meta=$(stat -c '%d:%i:%f:%u:%g' -- "$sf_parent" 2>/dev/null) || return 1
    [ -n "$sf_meta" ] || return 1
    printf 'parent\t%s\t%s\n' "$sf_parent" "$sf_meta"
    [ "$sf_parent" != / ] || break
    sf_parent=${sf_parent%/*}; [ -n "$sf_parent" ] || sf_parent=/
  done
}

# Only this fully recognized outer wrapper can add its selected helpers. The
# selector is projected through process_file's normal byte/hash/symlink limits;
# no grep, chmod or other command from the inspected wrapper is ever executed.
collect_service_delegate_sources() {
  case $1 in */bundles/*) return;; esac
  case $1 in */SASEnvironmentManager/agent-*/bin/hq-agent.sh) ;; *) return;; esac
  [ "$4" = yes ] || return
  sd_wrapper=$1 sd_hash=$2 sd_bytes=$3
  case $sd_wrapper in *[[:space:]]*) return;; esac
  [ "${#sd_hash}" -eq 64 ] || return
  case $sd_hash in *[!0-9a-f]*) return;; esac
  absolute_safe "$sd_wrapper" && [ -f "$sd_wrapper" ] && [ -r "$sd_wrapper" ] || return
  sd_parent=${sd_wrapper%/*}
  while [ "$sd_parent" != / ]; do
    [ -d "$sd_parent" ] && [ -x "$sd_parent" ] || return
    sd_parent=${sd_parent%/*}; [ -n "$sd_parent" ] || sd_parent=/
  done
  [ -x / ] || return
  if ! (ulimit -f 1024 2>/dev/null || :; S94_SOURCE=$sd_wrapper S94_SOURCE_SHA=$sd_hash S94_SOURCE_BYTES=$sd_bytes S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
      awk -v mode=service_delegate -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/input") > "$S94_PRIVATE/service-delegate.jsonl" 2> "$S94_PRIVATE/service-delegate.err"; then return; fi
  sd_line=$(awk '
    index($0,"\"key\":\"sas.service.delegate\"") && match($0,/"line":[0-9]+/) {
      v=substr($0,RSTART,RLENGTH);sub(/^"line":/,"",v);print v;n++
    }
    END {if(n!=1)exit 1}' "$S94_PRIVATE/service-delegate.jsonl") || return
  case $sd_line in ''|*[!0-9]*) return;; esac
  # Verify the original wrapper again within the same byte budget. Matching
  # metadata alone cannot detect a same-size/same-timestamp content change.
  [ $((TOTAL_BYTES+sd_bytes)) -le "$MAX_TOTAL_BYTES" ] || return
  sd_blocks=$((sd_bytes/1024+1))
  dd if="$sd_wrapper" of="$S94_PRIVATE/delegate-recheck" bs=1024 count="$sd_blocks" 2> "$S94_PRIVATE/delegate-recheck.err" || return
  [ "$(bytes "$S94_PRIVATE/delegate-recheck")" -eq "$sd_bytes" ] || return
  TOTAL_BYTES=$((TOTAL_BYTES+sd_bytes))
  hash_file "$S94_PRIVATE/delegate-recheck" && [ "$HASH" = "$sd_hash" ] || return
  service_delegate_fingerprint "$sd_wrapper" > "$S94_PRIVATE/delegate-after" || return
  awk 'NR==FNR {a[NR]=$0;n=NR;next} {if(a[FNR]!=$0)bad=1;m=FNR} END {exit(bad || m!=n)}' \
    "$S94_PRIVATE/delegate-before" "$S94_PRIVATE/delegate-after" || return
  S94_SOURCE=$sd_wrapper S94_SOURCE_SHA=$sd_hash S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED S94_DELEGATE_LINE=$sd_line \
    awk -f "$JSON_AWK" -f - > "$S94_PRIVATE/service-delegate-path.jsonl" <<'AWK'
BEGIN {
 p=ENVIRON["S94_SOURCE"]
 if(!safe(p))exit 1
 emit("sas.service.delegate_path_observation","{\"schema\":\"service-delegate-path-v1\",\"path\":" jquote(p) ",\"absolute_path\":true,\"symlink_free\":true,\"parent_chain_searchable\":true,\"regular_file\":true,\"whitespace_free\":true,\"fingerprint_stable\":true,\"probe_completed\":true,\"observer\":\"collector_account\",\"content_read\":false}","confirmed","filesystem_observation","Selected service wrapper path; stable filesystem metadata; captured source hash rechecked",ENVIRON["S94_DELEGATE_LINE"]+0)
}
AWK
  [ "$?" -eq 0 ] && append_facts "$OUT/collection/services/facts.jsonl" "$S94_PRIVATE/service-delegate-path.jsonl" || return
  sd_root=${sd_wrapper%/bin/hq-agent.sh}
  sd_selector=$sd_root/conf/rollback.properties
  # Controllers run before the ordinary properties plan. If another path has
  # already consumed this selector, decline targeted discovery instead of using
  # stale scratch bytes; the captured facts still remain available for review.
  pf_hash=
  process_file "$sd_selector" properties service_environment_agent_bundle_selector middle-tier
  [ "$pf_path" = "$sd_selector" ] && [ -n "$pf_hash" ] || return
  sd_bundle=$(awk '
    index($0,"\"key\":\"sas.service.bundle_selector\"") && match($0,/"bundle":"[-A-Za-z0-9_.]+"/) {
      v=substr($0,RSTART+10,RLENGTH-11);print v;n++
    }
    END {if(n!=1)exit 1}' "$S94_PRIVATE/file-facts.jsonl") || return
  case $sd_bundle in ''|.|..|*[!A-Za-z0-9_.-]*) return;; esac
  process_file "$sd_root/bundles/$sd_bundle/bin/hq-agent.sh" service_control selected_environment_agent_helper middle-tier
  process_file "$sd_root/bundles/$sd_bundle/bin/hq-agent-nowrapper.sh" service_control selected_environment_agent_helper middle-tier
}

process_file() {
  pf_path=$1 pf_mode=$2 pf_rule=$3 pf_roles=$4
  case $pf_path in
    */order_data/*/order.xml|*/order_data/*/order_ext.xml|*/install_doc/*/soi.html|*/install_doc/*/ordersummary.html)
      case $pf_mode in commercial|order_summary) ;; *)
        # Preserve explicitly supplied legacy offline media for inspection.
        [ "$OFFLINE" = yes ] && [ ! -s "$ri/orders" ] && [ "$pf_rule" = depot_order ] || return;;
      esac;;
    */Utilities/plan.*.xml|*/Utilities/plan.xml|*/plan_files/*.xml)
      case $pf_rule in explicit_plan|historical_plan|matched_plan) ;; *) return;; esac;;
  esac
  # An already present TXT has no proven refresh time or ViewRegistry options.
  # Preserve its evidence, but do not merge historical versions with fresh ones.
  if [ "$OFFLINE" = no ] && [ "$pf_mode" = registry_text ]; then pf_mode=registry_history; fi
  if [ "$OFFLINE" = no ] && [ "$pf_mode" = xml ]; then
    case $pf_rule:${pf_path##*/} in
      registry_xml:*|registry_xml_variant:*|additional_registry:*|*:registry.xml) pf_mode=registry_xml_history;;
    esac
  fi
  report_file_allowed "$pf_path" "$pf_mode" "$pf_rule" || return
  absolute_safe "$pf_path" || { inventory "$pf_path" '' '' "$pf_rule" "$pf_roles" not_available unsafe_path_or_link; return; }
  grep -F -x "$pf_path" "$S94_PRIVATE/seen" >/dev/null 2>&1 && return
  printf '%s\n' "$pf_path" >> "$S94_PRIVATE/seen"
  [ -f "$pf_path" ] && { [ "$pf_mode" = inventory ] || [ -r "$pf_path" ]; } || { inventory "$pf_path" '' '' "$pf_rule" "$pf_roles" not_available missing_or_unreadable; return; }
  file_size "$pf_path" || { inventory "$pf_path" '' '' "$pf_rule" "$pf_roles" not_available size_unavailable; return; }
  case $pf_rule in lifecycle_reference|lifecycle_historical_candidate|lifecycle_payload)
    inventory "$pf_path" "$FSIZE" '' "$pf_rule" "$pf_roles" partial "${pf_rule#lifecycle_}_content_not_interpreted_or_used_as_live_configuration"
    return;;
  esac
  if [ "$pf_rule" = unparsed_configuration ]; then
    if [ "$FILE_CONTENT" = original ]; then pf_mode=none
    else
      inventory "$pf_path" "$FSIZE" '' "$pf_rule" "$pf_roles" partial no_supported_parser_for_component_configuration
      return
    fi
  fi
  if [ "$FILE_CONTENT" = original ] && [ "$pf_mode" = inventory ]; then
    case $pf_path in /etc/init.d/*) pf_mode=service_control;; esac
  fi
  if [ "$pf_mode" = inventory ]; then
    if [ "$pf_rule" = operational_log_inventory ]; then
      pf_mtime=
      # stat reads inode metadata; never hash, tail, grep or decompress a log.
      if has stat; then pf_mtime=$(stat -c %Y -- "$pf_path" 2>/dev/null) || pf_mtime=; fi
      case $pf_mtime in *[!0-9]*) pf_mtime=;; esac
      inventory "$pf_path" "$FSIZE" '' "$pf_rule" "$pf_roles" completed metadata_only_not_read_or_executed '' '' '' "$pf_mtime"
      scalar_fact logs sas.log_locations "$pf_path" "$pf_path" 'operational log filename and filesystem metadata only; contents not read; active use not established' confirmed filesystem_inventory
      return
    fi
    inventory "$pf_path" "$FSIZE" '' "$pf_rule" "$pf_roles" completed metadata_only_not_read_or_executed
    case $pf_path in /etc/init.d/*)
      S94_INIT_PATH=$pf_path S94_SOURCE=$pf_path S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
        awk -f "$JSON_AWK" -f - > "$S94_PRIVATE/init-script.jsonl" <<'AWK'
BEGIN {p=ENVIRON["S94_INIT_PATH"]; n=split(p,a,"/");emit("sas.services","{\"init_script\":" s94_string(p) ",\"name\":" s94_string(a[n]) ",\"state\":\"not_queried\"}","confirmed","live_system","filesystem entry only; script never executed",0)}
AWK
      append_facts "$OUT/collection/services/facts.jsonl" "$S94_PRIVATE/init-script.jsonl"
    ;; esac
    return
  fi
  pf_max=$MAX_FILE_BYTES
  if [ "$FSIZE" -gt "$pf_max" ] || [ $((TOTAL_BYTES+FSIZE)) -gt "$MAX_TOTAL_BYTES" ]; then inventory "$pf_path" "$FSIZE" '' "$pf_rule" "$pf_roles" partial byte_limit_inventory_only; return; fi
  # dd reads at most the permitted bound + one block, even if the source grows.
  pf_blocks=$((pf_max/1024+1))
  pf_delegate_probe=no
  case $pf_path in */SASEnvironmentManager/agent-*/bin/hq-agent.sh)
    if service_delegate_fingerprint "$pf_path" > "$S94_PRIVATE/delegate-before"; then pf_delegate_probe=yes; fi;;
  esac
  if ! dd if="$pf_path" of="$S94_PRIVATE/input" bs=1024 count="$pf_blocks" 2> "$S94_PRIVATE/read.err"; then inventory "$pf_path" "$FSIZE" '' "$pf_rule" "$pf_roles" failed read_failed; return; fi
  pf_read=$(bytes "$S94_PRIVATE/input")
  if [ "$pf_read" -ne "$FSIZE" ] || [ "$pf_read" -gt "$pf_max" ]; then inventory "$pf_path" "$FSIZE" '' "$pf_rule" "$pf_roles" partial changed_during_read_or_limit; return; fi
  TOTAL_BYTES=$((TOTAL_BYTES+pf_read))
  hash_file "$S94_PRIVATE/input" || event source_hash failed hash_failed "$pf_path"
  pf_hash=$HASH
  # Classify only the bounded bytes whose hash is recorded here. Vendor UI
  # descriptors, text bundles and documented examples are not server settings.
  # Unknown/malformed shapes remain eligible for the normal parser/copy path.
  pf_reference_parser=
  case $pf_mode:$pf_path in
    xml:*/sas_webapps/*.war/*|xml:*/javadoc/javadoc-images/example*-cache.xml)
      pf_reference_parser=xml_classification;;
    properties:*/sas_webapps/*.war/*|properties:*/hq-engine/hq-server/webapps/ROOT/*|cfg:*/hq-engine/hq-server/webapps/ROOT/*)
      pf_reference_parser=properties_classification;;
  esac
  if [ -n "$pf_reference_parser" ] && [ -n "$pf_hash" ] && ! reference_source_override "$pf_path" "$pf_rule"; then
    if (ulimit -f 1024 2>/dev/null || :; S94_SOURCE=$pf_path S94_SOURCE_SHA=$pf_hash S94_SOURCE_BYTES=$pf_read S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
      awk -v mode="$pf_reference_parser" -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/input") > "$S94_PRIVATE/file-classification.jsonl" 2> "$S94_PRIVATE/file-classification.err"; then
      if awk 'NR==1 && index($0,"\"key\":\"collection.file_classification\"") && index($0,"\"decision\":\"expected_reference\"") {ok=1} END {exit !(NR==1 && ok)}' "$S94_PRIVATE/file-classification.jsonl"; then
        if append_facts "$OUT/collection/sas_configuration/facts.jsonl" "$S94_PRIVATE/file-classification.jsonl"; then
          inventory "$pf_path" "$FSIZE" "$pf_hash" lifecycle_reference "$pf_roles" partial reference_content_not_interpreted_or_used_as_live_configuration
          return
        fi
        event source_classification partial classification_output_unavailable "$pf_path"
      fi
    else
      event source_classification partial classification_failed_source_retained "$pf_path"
    fi
  fi
  pf_context_level_present= pf_level_hadoop_present=
  case $pf_path in */WorkspaceServer/WorkspaceServer.sh)
    pf_library_context=${pf_path%/WorkspaceServer/WorkspaceServer.sh}
    pf_context_level_present= pf_level_hadoop_present=
    if [ -f "$pf_library_context/level_env.sh" ]; then
      pf_context_level_present=true
    elif [ -r "$pf_library_context" ] && [ -x "$pf_library_context" ] && \
         [ ! -e "$pf_library_context/level_env.sh" ] && [ ! -L "$pf_library_context/level_env.sh" ]; then
      pf_context_level_present=false
    fi
    pf_library_level=${pf_library_context%/*}
    if [ -f "$pf_library_level/hadoop_env.sh" ]; then
      pf_level_hadoop_present=true
    elif [ -r "$pf_library_level" ] && [ -x "$pf_library_level" ] && \
         [ ! -e "$pf_library_level/hadoop_env.sh" ] && [ ! -L "$pf_library_level/hadoop_env.sh" ]; then
      pf_level_hadoop_present=false
    fi
    # Original-content archives still need this captured filesystem observation;
    # the offline parser must not guess file absence from an incomplete inventory.
    if [ "$FILE_CONTENT" = original ]; then
      if (ulimit -f 1024 2>/dev/null || :; S94_SOURCE=$pf_path S94_SOURCE_SHA=$pf_hash S94_SOURCE_BYTES=$pf_read S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
        S94_LIBRARY_CONTEXT_LEVEL_PRESENT=$pf_context_level_present S94_LIBRARY_HADOOP_PRESENT=$pf_level_hadoop_present \
        awk -v mode=library_presence -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/input") > "$S94_PRIVATE/library-presence.jsonl" 2> "$S94_PRIVATE/library-presence.err"; then
        append_facts "$OUT/collection/sas_configuration/facts.jsonl" "$S94_PRIVATE/library-presence.jsonl" || event library_presence partial observation_output_unavailable "$pf_path"
      else event library_presence partial observation_unavailable "$pf_path"
      fi
    fi
  ;; esac
  case $pf_path in */level_env.sh)
    pf_service_directory=${pf_path%/*}
    pf_service_hadoop_present=
    if [ -f "$pf_service_directory/hadoop_env.sh" ]; then
      pf_service_hadoop_present=true
    elif [ -d "$pf_service_directory" ] && [ -r "$pf_service_directory" ] && [ -x "$pf_service_directory" ] && \
         [ ! -e "$pf_service_directory/hadoop_env.sh" ] && [ ! -L "$pf_service_directory/hadoop_env.sh" ]; then
      pf_service_hadoop_present=false
    fi
    if (ulimit -f 1024 2>/dev/null || :; S94_SOURCE=$pf_path S94_SOURCE_SHA=$pf_hash S94_SOURCE_BYTES=$pf_read S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
      S94_SERVICE_HADOOP_PRESENT=$pf_service_hadoop_present \
      awk -v mode=service_source_presence -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/input") > "$S94_PRIVATE/service-source-presence.jsonl" 2> "$S94_PRIVATE/service-source-presence.err"; then
      append_facts "$OUT/collection/services/facts.jsonl" "$S94_PRIVATE/service-source-presence.jsonl" || event service_source_presence partial observation_output_unavailable "$pf_path"
    else event service_source_presence partial observation_unavailable "$pf_path"
    fi
  ;; esac
  [ "$pf_mode" != startup ] || collect_startup_guard_observations
  # BackupServer.ini can contain unrelated database credentials. Its newly
  # introduced source is always a selected sanitized projection, including
  # original-content mode; a local vault never requires copying those secrets.
  pf_delegate_projection=no
  case $pf_mode:$pf_path in
    wizard_paths:*) pf_delegate_projection=yes;;
    properties:*/SASEnvironmentManager/agent-*/conf/rollback.properties|\
    service_control:*/SASEnvironmentManager/agent-*/bundles/*/bin/hq-agent.sh|\
    service_control:*/SASEnvironmentManager/agent-*/bundles/*/bin/hq-agent-nowrapper.sh) pf_delegate_projection=yes;;
  esac
  if [ "$FILE_CONTENT" = original ] && [ "$pf_mode" != deployment_backup ] && [ "$pf_delegate_projection" != yes ]; then
    # Some portable awk implementations truncate a record at the first NUL.
    # A binary configuration cannot be screened as ordinary text.
    if ! tr -d '\000' < "$S94_PRIVATE/input" > "$S94_PRIVATE/text-check" ||
       [ "$(bytes "$S94_PRIVATE/text-check")" != "$pf_read" ]; then
      inventory "$pf_path" "$FSIZE" "$pf_hash" "$pf_rule" "$pf_roles" partial unsafe_binary_configuration
      return
    fi
    pf_parser=$pf_mode
    if export_original_file "$S94_PRIVATE/input" "ficheiros$pf_path" "$pf_parser" "$pf_path" file; then
      account_candidates "$pf_path" "$OUT/ficheiros$pf_path" "$pf_parser"
      pf_copy_reason=original_copy_complete_parse_in_application
      [ "$EXPORTED_KIND" = original ] || pf_copy_reason=sanitized_copy_parse_in_application
      inventory "$pf_path" "$FSIZE" "$pf_hash" "$pf_rule" "$pf_roles" completed "$pf_copy_reason" "$EXPORTED_ORIGINAL" "$EXPORTED_KIND" "$pf_parser"
      case $pf_parser:$pf_path in
        grid:*/lsf.conf|grid:*/js.conf)
          : > "$S94_PRIVATE/grid-configuration"
          gl_key=LSF_LICENSE_FILE
          [ "${pf_path##*/}" != js.conf ] || gl_key=JS_LICENSE_FILE
          awk -v key="$gl_key" -f "$JSON_AWK" -f - "$OUT/ficheiros$pf_path" >> "$S94_PRIVATE/$gl_key" <<'AWK'
$0 ~ ("^[ \t]*" key "[ \t]*=") {
  sub(/^[^=]*=[ \t]*/,""); sub(/[ \t]+#.*/,""); sub(/[ \t\r]+$/,"")
  if (/^"[^"]+"$/ || /^\047[^\047]+\047$/) $0=substr($0,2,length($0)-2)
  if (/^\/[A-Za-z0-9_+.\/ -]+$/ && !/\/\// && safe($0)) print
  else print ""
}
AWK
          ;;
      esac
    else
      inventory "$pf_path" "$FSIZE" "$pf_hash" "$pf_rule" "$pf_roles" partial original_copy_unavailable
    fi
    collect_service_delegate_sources "$pf_path" "$pf_hash" "$pf_read" "$pf_delegate_probe"
    return
  fi
  if [ "$FILE_CONTENT" != original ]; then account_candidates "$pf_path" "$S94_PRIVATE/input" "$pf_mode"; fi
  case $pf_mode in sid|registry_text|registry_history|registry_xml_history) pf_domain=sas_installation;; grid) pf_domain=grid;; startup|service_control) pf_domain=services;; *) pf_domain=sas_configuration;; esac
  if (ulimit -f 16384 2>/dev/null || :; S94_EXPECTED_ORDER=${5:-} S94_SOURCE=$pf_path S94_SOURCE_SHA=$pf_hash S94_SOURCE_BYTES=$pf_read S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
    S94_LIBRARY_CONTEXT_LEVEL_PRESENT=$pf_context_level_present S94_LIBRARY_HADOOP_PRESENT=$pf_level_hadoop_present \
    awk -v mode="$pf_mode" -f "$JSON_AWK" -f "$FILES_AWK" "$S94_PRIVATE/input") > "$S94_PRIVATE/file-facts.jsonl" 2> "$S94_PRIVATE/parse.err"; then
    pf_state=completed pf_reason=interpreted_allowlist_review_parse_status
    if ! awk 'index($0,"\"key\":\"collection.file_parse\"") {seen=1; if(index($0,"\"status\":\"completed\"")) ok=1} END {exit !(seen && ok)}' "$S94_PRIVATE/file-facts.jsonl"; then
      pf_state=partial; pf_reason=parser_reports_incomplete_or_unavailable_fields
    fi
    EXPORTED_CONTENT=
    if append_facts "$OUT/collection/$pf_domain/facts.jsonl" "$S94_PRIVATE/file-facts.jsonl"; then
      if ! export_file_content "$pf_path"; then pf_state=partial; pf_reason=collected_content_export_limit_or_failure; fi
    else pf_state=partial; pf_reason=structured_output_limit; fi
    inventory "$pf_path" "$FSIZE" "$pf_hash" "$pf_rule" "$pf_roles" "$pf_state" "$pf_reason" "$EXPORTED_CONTENT"
  else
    # Parsers may emit a structured unavailable result before a nonzero exit.
    # Do not append potentially truncated JSON after a fatal parser/size error.
    inventory "$pf_path" "$FSIZE" "$pf_hash" "$pf_rule" "$pf_roles" partial unsupported_or_invalid_content
    event source_parser partial unsupported_or_invalid_content "$pf_path"
  fi
  collect_service_delegate_sources "$pf_path" "$pf_hash" "$pf_read" "$pf_delegate_probe"
}
collect_files() {
  if [ -f "$S94_PRIVATE/discovery-classifier-inputs" ]; then
    # Preserve the actual controller hashes used by discovery decisions. A
    # changing source stays an explicit conflict; it cannot silently inherit
    # the final on-disk bytes' hash. Contents are never exported.
    sort -u "$S94_PRIVATE/discovery-classifier-inputs" | awk -F '\t' '
      {if(!seen[$1]++){order[++n]=$1;size[$1]=$2;hash[$1]=$3}else changed[$1]=1}
      END {for(i=1;i<=n;i++){p=order[i];print p "\t" size[p] "\t" (hash[p]!=""?hash[p]:"-") "\t" (changed[p]?"partial":"completed")}}' > "$S94_PRIVATE/discovery-classifier-inventory"
    while IFS="$TAB" read -r ci_path ci_size ci_hash ci_state; do
      [ "$ci_hash" != - ] || ci_hash=
      ci_reason=bounded_classification_input_hashed_content_not_exported
      if [ "$ci_state" = partial ]; then ci_reason=classification_source_changed_during_discovery; fi
      if [ -z "$ci_hash" ] && [ "$ci_state" = completed ]; then
        ci_state=partial; ci_reason=classification_input_hash_unavailable
      fi
      inventory "$ci_path" "$ci_size" "$ci_hash" discovery_classification_input all "$ci_state" "$ci_reason"
      printf '%s\n' "$ci_path" >> "$S94_PRIVATE/seen"
    done < "$S94_PRIVATE/discovery-classifier-inventory"
  fi
  # Explicit operator selection takes priority over catalogue classification
  # and general-scan byte budgets, even with a custom filename under a root.
  if [ -n "$PLAN" ]; then process_file "$PLAN" xml explicit_plan all; fi
  collect_installation_resources
  collect_discovered_files
  while IFS="$TAB" read -r rid rroles rroot rpattern rmode rrequire rsensitive rpurpose; do
    case $rid in ''|'#'*|id) continue;; esac
    role_applies "$rroles" || continue
    if [ "$rroot" = system ]; then
      if [ "$OFFLINE" = no ]; then
        case $rpattern in etc/init.d/*)
          sysv_seen=0
          for sysv_path in /etc/init.d/*; do
            [ -e "$sysv_path" ] || [ -L "$sysv_path" ] || continue
            sysv_seen=$((sysv_seen+1)); [ "$sysv_seen" -le 500 ] || { event sysv_inventory partial entry_limit /etc/init.d; break; }
            case ${sysv_path#/} in $rpattern) process_file "$sysv_path" "$rmode" "$rid" "$rroles"; printf '%s\n' "$rid" >> "$S94_PRIVATE/matched";; esac
          done;;
          etc/security/limits.d/*)
            limits_seen=0
            for limits_path in /etc/security/limits.d/*; do
              [ -e "$limits_path" ] || [ -L "$limits_path" ] || continue
              limits_seen=$((limits_seen+1)); [ "$limits_seen" -le 500 ] || { event limits_inventory partial entry_limit /etc/security/limits.d; break; }
              case ${limits_path#/} in $rpattern) process_file "$limits_path" "$rmode" "$rid" "$rroles"; printf '%s\n' "$rid" >> "$S94_PRIVATE/matched";; esac
            done;;
          *) process_file "/$rpattern" "$rmode" "$rid" "$rroles"; printf '%s\n' "$rid" >> "$S94_PRIVATE/matched";;
        esac
      fi
    fi
    case $rroot in
      depot) if [ -z "$DEPOT" ]; then continue; fi;;
      plan) if [ -z "$PLAN" ]; then continue; fi;;
      grid) if [ -z "$GRID_ROOT" ] && [ -z "$PM_ROOT" ]; then
        if ! awk -F '\t' '$1=="grid" {found=1} END {exit !found}' "$S94_PRIVATE/discovery-roots"; then continue; fi
      fi;;
      system) [ "$OFFLINE" = no ] || continue;;
    esac
    if ! grep -F -x "$rid" "$S94_PRIVATE/matched" >/dev/null 2>&1; then
      inventory "$rroot:$rpattern" '' '' "$rid" "$rroles" not_available "not_found_within_selected_roots_and_bounds;$rrequire"
    fi
  done < "$CATALOG"
  if [ -n "$MEASURE_DEPOT" ] && readable_dir "$MEASURE_DEPOT"; then
    DEPOT=$MEASURE_DEPOT
    # -h is optional on POSIX du. Keep the exact KiB probe below as the
    # portable fallback and as the existing numeric observation. Neither
    # result establishes the vendor's minimum required download space.
    run_bounded depot_size_human "$COMMAND_TIMEOUT" du -sh "$DEPOT"
    if [ "$CMD_STATE" = completed ]; then
      system_parse depot_human sas_installation "$CMD_OUT" "du -sh $DEPOT"
    elif [ "$FILE_CONTENT" != original ]; then
      scalar_fact sas_installation sas.paths.depot_size_human '' "du -sh $DEPOT" 'human-readable allocated size unavailable; numeric probe follows' not_found
    fi
    run_bounded depot_size "$COMMAND_TIMEOUT" du -sk "$DEPOT"
    if [ "$CMD_STATE" = completed ]; then system_parse depot sas_installation "$CMD_OUT" "du -sk $DEPOT; allocated size, no symbolic-link traversal"
    else event depot_size partial size_not_determined_within_command_limit "$DEPOT"; fi
  fi
}

append_sas_facts() {
  aq_target=$1 aq_input=$2
  if [ "$(bytes "$aq_input")" -le 16777216 ]; then append_facts "$aq_target" "$aq_input"; return; fi
  # A Metadata query may expand beyond a single importer-compatible stream.
  # Split only at JSONL record boundaries; append_facts enforces global bounds.
  aq_dir=$S94_PRIVATE/query-fact-parts
  mkdir -p "$aq_dir"
  rm -f "$aq_dir"/*.jsonl
  if ! S94_PART_DIR=$aq_dir awk '
    BEGIN {part=1;size=0}
    {n=length($0)+1;if(n>1048576)exit 2
     if(size+n>16777216){close(path);part++;size=0}
     if(part>16)exit 2
     path=ENVIRON["S94_PART_DIR"] "/" sprintf("%04d",part) ".jsonl"
     print $0 > path;size+=n}
  ' "$aq_input"; then event sas_query_parser partial query_record_or_output_limit; return 1; fi
  for aq_part in "$aq_dir"/*.jsonl; do
    append_facts "$aq_target" "$aq_part" || return 1
  done
}

sas_literal() { printf "'"; printf '%s' "$1" | sed "s/'/''/g"; printf "'"; }
run_sas_phase() {
  rs_phase=$1 rs_program=$2
  rs_dir=$S94_PRIVATE/$rs_phase
  mkdir "$rs_dir" "$rs_dir/raw"
  protect_dir "$rs_dir"
  cp "$SCRIPT_DIR/$rs_program" "$rs_dir/query.sas" || { event "$rs_phase" failed trusted_program_unavailable; return; }
  : > "$rs_dir/driver.sas"; protect_file "$rs_dir/driver.sas"
  {
    printf 'options nosource nosource2 nomprint nomlogic nosymbolgen;\ndata _null_;\n'
    printf "call symputx('SAS94_OUTPUT_DIR', "; sas_literal "$rs_dir/raw"; printf ", 'G');\n"
    if [ "$rs_phase" = metadata ]; then
      printf "call symputx('SAS94_METADATA_REPOSITORY', "; sas_literal "$META_REPOSITORY"; printf ", 'G');\n"
      printf "call symputx('SAS94_EXTENDED_METADATA', '1', 'G');\n"
    fi
    printf 'run;\n'
    if [ "$rs_phase" = metadata ]; then
      printf 'options metaserver='; sas_literal "$META_HOST"; printf ' metaport=%s metarepository=' "$META_PORT"; sas_literal "$META_REPOSITORY"
      printf ' metaprotocol=bridge metauser='; sas_literal "$META_USER"; printf ' metapass='
      # Credential read as data from a private file; never argv/environment.
      awk 'NR==1 {gsub(/\047/,"\047\047"); printf "\047%s\047",$0}' "$SECRET_FILE"
      printf ';\n'
    fi
    printf '%%include '; sas_literal "$rs_dir/query.sas"; printf ';\n'
    printf "options metapass='' metauser='';\nendsas;\n"
  } > "$rs_dir/driver.sas"
  # Default invocation requested by the operator: sas file.sas -log path.
  # Keep explicit advanced overrides, but never impose a discovered config.
  set -- "$SAS_EXE" "$rs_dir/driver.sas" -log "$rs_dir/batch.log"
  if [ "$SAS_CONFIG_SET" = yes ] && [ -n "$SAS_CONFIG" ]; then set -- "$@" -config "$SAS_CONFIG"; fi
  [ -z "$TLS_CA" ] || set -- "$@" -sslcalistloc "$TLS_CA"
  rs_invocation="cd $(registry_quote "$rs_dir") &&"
  for rs_argument do rs_invocation="$rs_invocation $(registry_quote "$rs_argument")"; done
  # Use the operator's normal SAS environment and installation defaults.
  COMMAND_CWD=$rs_dir
  run_bounded sas_$rs_phase "$SAS_TIMEOUT" "$@"
  COMMAND_CWD=
  rs_state=$CMD_STATE rs_rc=$CMD_RC rs_found=no rs_valid=no rs_result_index=0 rs_log_error=no
  if [ -f "$rs_dir/batch.log" ] &&
     LC_ALL=C grep -E '^[[:space:]]*ERROR([[:space:]]+[0-9]+-[0-9]+)?:' "$rs_dir/batch.log" >/dev/null 2>&1; then
    rs_log_error=yes
    event sas_${rs_phase}_validation failed sas_batch_log_contains_errors "gerados/sas-$rs_phase/batch.log"
  fi
  if [ "$rs_state" != completed ] && [ "$FILE_CONTENT" != original ]; then
    # Export fixed diagnostic categories only, never arbitrary log text: SAS
    # startup text is kept only in the restricted original-file payload below,
    # never in console messages, JSON facts or the human summary.
    {
      for rs_log in "$S94_PRIVATE/command.out" "$S94_PRIVATE/command.err" "$rs_dir/batch.log"; do
        [ ! -f "$rs_log" ] || dd if="$rs_log" bs=1024 count=1024 2>/dev/null
      done
    } | awk '
      function note(code) {if(!seen[code]++)print code;found=1}
      {line=tolower($0)
       if(line~/license.*(expired|invalid)|setinit.*(expired|invalid)|site validation|authorization.*expired/)note("sas_diagnostic_license")
       if(line~/unrecognized.*option|invalid.*option|option.*(not recognized|not valid)/)note("sas_diagnostic_option")
       if(line~/(unable|cannot|could not).*open.*config/)note("sas_diagnostic_config")
       if(line~/permission denied|insufficient authorization to access/)note("sas_diagnostic_access")
       if(line~/error while loading shared libraries|cannot open shared object file/)note("sas_diagnostic_libraries")
       if(line~/no space left on device/)note("sas_diagnostic_disk")
       if(line~/initialization.*failed|failed.*initialization/)note("sas_diagnostic_initialization")
       if(match($0,/ERROR [0-9]+-[0-9]+/)) {code=substr($0,RSTART+6,RLENGTH-6);note("sas_diagnostic_error_" code)}
      }
      END {if(!found)print "sas_diagnostic_unidentified"}
    ' > "$rs_dir/diagnostics.txt"
    while IFS= read -r rs_diagnostic; do
      event sas_${rs_phase}_diagnostic partial "$rs_diagnostic"
    done < "$rs_dir/diagnostics.txt"
  fi
  for rs_result in "$rs_dir/raw"/"$rs_phase"-*; do
    readable_dir "$rs_result" || continue
    rs_found=yes; rs_result_index=$((rs_result_index+1))
    if [ "$rs_result_index" -gt 9999 ]; then event sas_$rs_phase partial query_output_directory_limit; break; fi
    rs_result_relative=gerados/sas-$rs_phase/resultado-$(printf '%04d' "$rs_result_index")
    rs_complete=yes
    set --
    case $rs_phase in
      runtime) rs_names='runtime-context.csv runtime-options.csv runtime-libraries.csv runtime-status.csv product-status.log setinit.log';;
      metadata) rs_names='metadata-context.csv metadata-objects.csv metadata-attributes.csv metadata-associations.csv metadata-status.csv';;
    esac
    for rs_name in $rs_names; do
      rs_path=$rs_result/$rs_name
      if readable_file "$rs_path" && file_size "$rs_path" && [ "$FSIZE" -le "$MAX_FILE_BYTES" ]; then
        set -- "$@" "$rs_path"
        if [ "$FILE_CONTENT" = original ]; then
          S94_CAPTURE_CWD=$rs_dir S94_CAPTURE_PROBE=sas_$rs_phase S94_CAPTURE_STATUS=$rs_state S94_CAPTURE_EXIT_CODE=$rs_rc S94_CAPTURE_OUTPUT_FILE=$rs_path
          if ! export_original_file "$rs_path" "$rs_result_relative/$rs_name" "sas:$rs_phase" "$rs_invocation" command; then
            rs_complete=no; event sas_$rs_phase partial raw_query_output_not_exported "$rs_name"
          fi
        else
          hash_file "$rs_path" || :
          inventory "$rs_path" "$FSIZE" "$HASH" "sas_query_$rs_phase" "$ROLES" completed trusted_query_output_parsed_not_copied
        fi
      else rs_complete=no; event sas_$rs_phase partial expected_output_unavailable "$rs_name"; fi
    done
    if [ "$FILE_CONTENT" = original ]; then
      if [ "$rs_complete" = yes ]; then
        event sas_${rs_phase}_outputs completed raw_query_outputs_preserved_pending_application_parse "$rs_result_relative"
      else event sas_${rs_phase}_outputs partial raw_query_outputs_incomplete "$rs_result_relative"; fi
      # No SAS result validation or report normalization occurs on the host.
      continue
    fi
    if [ "$#" -eq 0 ]; then event sas_$rs_phase partial no_accepted_query_files; continue; fi
    if S94_BATCH_ERROR=$rs_log_error S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED awk -v mode="${rs_phase}_check" -f "$JSON_AWK" -f "$RESULTS_AWK" "$@" > "$S94_PRIVATE/check.out" 2> "$S94_PRIVATE/check.err"; then
      if [ "$rs_state" = completed ] && [ "$rs_rc" -eq 0 ] && [ "$rs_log_error" = no ]; then event sas_${rs_phase}_validation completed expected_query_results_present; rs_valid=yes
      else event sas_${rs_phase}_validation partial batch_failed_with_some_query_results; fi
    else event sas_${rs_phase}_validation partial query_errors_missing_status_or_unrecognized_logs; fi
    rs_domain=sas_session; [ "$rs_phase" != metadata ] || rs_domain=metadata
    if (ulimit -f 262144 2>/dev/null || :; S94_BATCH_ERROR=$rs_log_error S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
      awk -v mode="$rs_phase" -v salvage=1 -f "$JSON_AWK" -f "$RESULTS_AWK" "$@") > "$S94_PRIVATE/results.jsonl" 2> "$S94_PRIVATE/results.err"; then
      append_sas_facts "$OUT/collection/$rs_domain/facts.jsonl" "$S94_PRIVATE/results.jsonl"
    else event sas_${rs_phase}_parser partial invalid_or_excessive_output; fi
    if [ "$rs_phase" = metadata ]; then
      if (ulimit -f 262144 2>/dev/null || :; S94_BATCH_ERROR=$rs_log_error S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED \
        awk -v mode=endpoints -v salvage=1 -f "$JSON_AWK" -f "$RESULTS_AWK" "$@") > "$S94_PRIVATE/endpoints.jsonl" 2> "$S94_PRIVATE/endpoints.err"; then
        append_facts "$OUT/collection/metadata/endpoints.jsonl" "$S94_PRIVATE/endpoints.jsonl"
      else event metadata_endpoints partial invalid_or_excessive_output; fi
      if (ulimit -f 262144 2>/dev/null || :; S94_BATCH_ERROR=$rs_log_error S94_HOST=$FACT_HOST S94_COLLECTED_AT=$STARTED S94_LOCAL_HOST=$OBSERVED_HOST S94_LOCAL_FQDN=$OBSERVED_FQDN \
        awk -v mode=components -v salvage=1 -f "$JSON_AWK" -f "$RESULTS_AWK" "$@") > "$S94_PRIVATE/metadata-components.jsonl" 2> "$S94_PRIVATE/metadata-components.err"; then
        append_facts "$OUT/collection/metadata/components.jsonl" "$S94_PRIVATE/metadata-components.jsonl"
      else event metadata_components partial invalid_or_excessive_output; fi
    fi
  done
  [ "$rs_found" = yes ] || event sas_$rs_phase not_available no_query_output_directory
  if [ "${FILE_CONTENT:-original}" = original ]; then
    # Keep all streams from this invocation, including empty successful ones.
    # Driver, query source and credential files are never exported.
    for rs_diagnostic_name in stdout.txt stderr.txt batch.log; do
      case $rs_diagnostic_name in
        stdout.txt) rs_diagnostic_source=$S94_PRIVATE/command.out;;
        stderr.txt) rs_diagnostic_source=$S94_PRIVATE/command.err;;
        batch.log) rs_diagnostic_source=$rs_dir/batch.log;;
      esac
      if readable_file "$rs_diagnostic_source"; then
        S94_CAPTURE_CWD=$rs_dir S94_CAPTURE_PROBE=sas_$rs_phase S94_CAPTURE_STATUS=$rs_state S94_CAPTURE_EXIT_CODE=$rs_rc
        # stdout/stderr are command streams backed by a reused private buffer,
        # not distinct output files. Only batch.log has a phase-specific file.
        [ "$rs_diagnostic_name" != batch.log ] || S94_CAPTURE_OUTPUT_FILE=$rs_diagnostic_source
        if ! export_original_file "$rs_diagnostic_source" "gerados/sas-$rs_phase/$rs_diagnostic_name" none "$rs_invocation" command; then
          event sas_${rs_phase}_diagnostic partial startup_output_export_failed
        fi
      else event sas_${rs_phase}_diagnostic not_available startup_output_not_created "$rs_diagnostic_name"; fi
    done
  fi
}
collect_sas() {
  if [ "$SAS_REQUIRED" = no ]; then event sas_session not_applicable outside_selected_runtime_tiers; return; fi
  if [ "$OFFLINE" = yes ]; then event sas_session not_applicable offline_files_only; return; fi
  if [ "$SKIP_SAS" = yes ] || [ "$SAS_EXECUTABLE_SKIPPED" = yes ]; then event sas_session not_applicable explicitly_skipped; return; fi
  if ! readable_executable "$SAS_EXE"; then event sas_session not_available executable_missing_or_inaccessible; return; fi
  run_sas_phase runtime Collect-SAS94-Runtime.sas
  if [ "$META_COLLECTED" = no ]; then
    if [ -n "$META_HOST" ] && [ -n "$SECRET_FILE" ]; then run_sas_phase metadata Collect-SAS94-Metadata.sas
    elif [ "$METADATA_TIER" = no ]; then event metadata not_applicable outside_selected_metadata_tier
    elif [ "$SKIP_METADATA" = yes ] || [ "$METADATA_CONNECTION_SKIPPED" = yes ]; then event metadata not_applicable explicitly_skipped
    else event metadata not_available connection_not_supplied; fi
  fi
  if [ "$(printf '%s\n' "$SAS_HOMES" | wc -l)" -gt 1 ]; then event sas_instances partial only_selected_executable_batch_queried_other_instances_have_file_inventory; fi
}
collect_grid() {
  case ,$ROLES, in *,grid,*) ;; *) event grid not_applicable outside_selected_roles; return;; esac
  if [ "$OFFLINE" = yes ]; then event grid not_applicable offline_files_only; return; fi
  for gcmd in lsid bhosts bqueues; do
    gexe=$gcmd
    if ! has "$gexe" && [ -n "${LSF_BINDIR:-}" ] && readable_file "$LSF_BINDIR/$gcmd" && [ -x "$LSF_BINDIR/$gcmd" ]; then gexe=$LSF_BINDIR/$gcmd; fi
    case $gcmd in lsid) run_bounded "$gcmd" "$COMMAND_TIMEOUT" "$gexe";; *) run_bounded "$gcmd" "$COMMAND_TIMEOUT" "$gexe" -w;; esac
    [ "$CMD_STATE" != completed ] || system_parse "$gcmd" grid "$CMD_OUT" "$gcmd read-only LSF query"
  done
  collect_process_manager
}
collect_process_manager() {
  pm_admin=
  for pm_program in "${PM_BIN:+$PM_BIN/jadmin}" "${JS_BINDIR:+$JS_BINDIR/jadmin}"; do
    if [ -n "$pm_program" ] && readable_executable "$pm_program"; then pm_admin=$pm_program; break; fi
  done
  if [ -z "$pm_admin" ] && has jadmin; then pm_admin=$(command -v jadmin); fi
  if [ -z "$pm_admin" ]; then
    event process_manager not_available jadmin_not_located
    return
  fi
  # Set only the selected configuration directory, never source js.conf or
  # installation scripts. These probes do not alter flows or daemon state.
  if [ -n "$PM_ROOT" ]; then JS_ENVDIR=$PM_ROOT; export JS_ENVDIR; fi
  run_bounded pm_version "$COMMAND_TIMEOUT" "$pm_admin" -V
  [ "$CMD_STATE" != completed ] || system_parse pm_version grid "$CMD_OUT" 'jadmin -V; Process Manager version'
  run_bounded pm_help "$COMMAND_TIMEOUT" "$pm_admin" -h
  # PM releases differ. Query status only when the installed command lists the
  # read-only showstatus subcommand; do not guess an administrative operation.
  if LC_ALL=C grep -E '(^|[^[:alnum:]_])showstatus([^[:alnum:]_]|$)' "$CMD_OUT" "$S94_PRIVATE/command.err" >/dev/null 2>&1; then
    run_bounded pm_status "$COMMAND_TIMEOUT" "$pm_admin" showstatus
    [ "$CMD_STATE" != completed ] || system_parse pm_status grid "$CMD_OUT" 'jadmin showstatus; Process Manager status'
  else event process_manager partial status_command_not_advertised_by_jadmin; fi
}
write_identity() {
  S94_CLIENT=$CLIENT S94_ENVIRONMENT=$ENVIRONMENT S94_SERVER_LABEL=$SERVER_LABEL S94_ROLES=$ROLES S94_HOST=$OBSERVED_HOST S94_COLLECTED_AT=$STARTED \
  S94_SELECTED_ROLES=$SELECTED_ROLES S94_REPORT_IDENTITY=$REPORT_IDENTITY_APPLICABLE S94_TIER_ID=$TIER_ID \
  S94_ID=$COLLECTION_ID S94_VERSION=$VERSION S94_HASH_TOOL=$HASH_TOOL S94_OFFLINE=$OFFLINE S94_ARCHIVE_KIND=$ARCHIVE_KIND S94_FILE_CONTENT=$FILE_CONTENT \
  awk -f "$JSON_AWK" -f - > "$OUT/collection.json" <<'AWK'
BEGIN {
  n=split(ENVIRON["S94_ROLES"],roles,","); r=""; for(i=1;i<=n;i++) r=(r) (r!=""?",":"") jquote(roles[i])
  n=split(ENVIRON["S94_SELECTED_ROLES"],roles,","); selected=""; for(i=1;i<=n;i++) selected=(selected) (selected!=""?",":"") jquote(roles[i])
  identity_scope=",\"selected_roles\":[" selected "],\"tier_identifier\":" jquote(ENVIRON["S94_TIER_ID"]) ",\"report_identity_applicable\":" (ENVIRON["S94_REPORT_IDENTITY"]=="yes"?"true":"false")
  hashed=ENVIRON["S94_HASH_TOOL"]!=""
  print "{\"schema\":\"sas94-shell-collection-v1\",\"file_content\":" jquote(ENVIRON["S94_FILE_CONTENT"]) ",\"collector_version\":" jquote(ENVIRON["S94_VERSION"]) ",\"collection_id\":" jquote(ENVIRON["S94_ID"]) ",\"client\":" (ENVIRON["S94_CLIENT"]!=""?s94_string(ENVIRON["S94_CLIENT"]):"null") identity_scope ",\"environment\":" s94_string(ENVIRON["S94_ENVIRONMENT"]) ",\"hostname\":" s94_string(host) ",\"server_label\":" s94_string(ENVIRON["S94_SERVER_LABEL"]) ",\"roles\":[" r "],\"collected_utc\":" jquote(collected_at) ",\"mode\":" jquote(ENVIRON["S94_OFFLINE"]=="yes"?"offline_files_only":"live_linux_host") ",\"hash_algorithm\":" (hashed?"\"sha256\"":"null") ",\"hash_status\":" jquote(hashed?"completed":"not_available") ",\"archive_format\":" jquote(ENVIRON["S94_ARCHIVE_KIND"]) "}"
}
AWK
}
finalize() {
  write_identity
  awk 'BEGIN {print "{\"schema\":\"sas94-command-audit-v1\",\"commands\":["}
       NF {if(n++)printf ",\n";printf "%s",$0}
       END {print "\n]}"}' "$S94_PRIVATE/command-audit.jsonl" > "$OUT/reports/command-audit.json" || fail 'Falha no resumo dos comandos.'
  cat > "$OUT/reports/configuration-input.txt" <<'EOF'
SAS 9.4 configuration input contract v1
Keep one intact package per host and execution. Do not rename or flatten sources.
collection.json records identity, date and file_content (original or extracts).
Default original mode:
- ficheiros/<original absolute path without leading slash> contains original or explicitly sanitized files.
- evidence/original-files.jsonl binds every payload to its original file or command,
  source hash, size, host, date and the parser to run on the analysis machine.
- evidence/files.jsonl distinguishes original, sanitized, sanitized_fields and not_exported.
  Sanitized copies have a separate digest and a sanitized_from index record.
- gerados/ contains complete generated Registry files and available SAS diagnostics.
The application verifies the package before parsing originals. Unknown fields stay
available in the original for later analysis. Sensitive values can exist in raw
configuration and diagnostic files; keep the package private. The private Metadata
driver and dedicated credential stores are not included.
Legacy extracts mode:
- evidence/configuration/NNNNNN-basename.jsonl contains selected sanitized fields.
- ficheiros/*.extrato.txt contains readable projections, not original source bytes.
- evidence/source-tree.jsonl binds projections to their source and SHA-256.
Facts may span facts-0002.jsonl, etc. Source commands are provenance, never executed
by the importer. No scripts collected from the installation are run by the parser.
Both modes include reports/command-audit.json: sanitized command/cwd, exit status,
wall-clock duration and stream byte counts. The audit contains no stream content.
See reports/RELATORIO_RECOLHA.txt for copies, omissions, failures and generated files.
EOF
  cat > "$OUT/reports/startup-services.txt" <<'EOF'
Section 4.1.10 service scope: sas.servers membership and Deployment Agent.
The collector searches each configuration level for sas.servers, sas.servers.pre,
sas.servers.mid and recognized service scripts; discovery does not execute them.
Original mode preserves authorized files under ficheiros/ for server parsing.
Check the inventory for sanitized copies, restricted projections and omissions.
In extracts mode selected fields are parsed on the collector host.
The index evidence/files.jsonl records source paths, hashes, copies and omissions.
Only supported literal controller statements establish mapped membership. Indirect
calls, dynamic instance lists, external configuration and multiline syntax may
require review. A function definition is not a call; a companion file alone does
not prove invocation. File presence and ownership do not prove service health,
Run As identity, resolved dependencies or execution success.
EOF
  # Count operation records once at their top level. Nested source/component
  # statuses are evidence, not additional command or file failures.
  awk -v mode=status_summary -f "$HUMAN_AWK" "$OUT/validation/events.jsonl" "$OUT/evidence/files.jsonl" "$OUT"/collection/*/*.jsonl > "$OUT/validation/report.json" || fail 'Falha ao resumir os estados de recolha.'
  set -- "$OUT/collection.json" "$OUT/validation/report.json" "$OUT/validation/events.jsonl" "$OUT/evidence/files.jsonl" "$OUT/evidence/original-files.jsonl" "$OUT"/collection/*/facts.jsonl
  for human_shard in "$OUT"/collection/*/facts-[0-9]*.jsonl; do
    [ ! -f "$human_shard" ] || set -- "$@" "$human_shard"
  done
  for human_components in "$OUT/collection/sas_configuration/components.jsonl"; do
    [ ! -f "$human_components" ] || set -- "$@" "$human_components"
  done
  for human_projection in "$OUT"/evidence/configuration/*.jsonl; do
    [ ! -f "$human_projection" ] || set -- "$@" "$human_projection"
  done
  mkdir -p -m 700 "$OUT/ficheiros" || fail 'Não foi possível criar a pasta dos ficheiros recolhidos.'
  if ! S94_REPORT_DIR="$OUT/reports" S94_COLLECTION_DIR="$OUT" awk -f "$HUMAN_AWK" "$@" > "$OUT/reports/RELATORIO_RECOLHA.txt"; then
    fail 'Não foi possível criar o relatório legível; resultados conservados na pasta.'
  fi
  printf '%s\n' 'Abra RELATORIO_RECOLHA.txt nesta pasta. Inclui o resultado, as falhas e o índice da pasta ficheiros/.' > "$OUT/reports/collection-report.txt"
  # Source-shaped paths are validated by the renderer before creation.
  (cd "$OUT" && { printf 'collection.json\n'; find collection evidence validation reports ficheiros -type f -print; if [ -d gerados ]; then find gerados -type f -print; fi; }) | sort > "$S94_PRIVATE/payloads"
  : > "$OUT/manifest/files.jsonl"
  : > "$S94_PRIVATE/checksums"
  while IFS= read -r fn; do
    protect_file "$OUT/$fn"
    n=$(bytes "$OUT/$fn")
    hash_file "$OUT/$fn" || fail 'Falha no hash de um resultado; a pasta foi conservada sem pacote validado.'
    S94_PAYLOAD=$fn S94_PAYLOAD_BYTES=$n S94_PAYLOAD_HASH=$HASH awk -f "$JSON_AWK" -f - >> "$OUT/manifest/files.jsonl" <<'AWK'
BEGIN {h=ENVIRON["S94_PAYLOAD_HASH"]; print "{\"path\":" jquote(ENVIRON["S94_PAYLOAD"]) ",\"bytes\":" (ENVIRON["S94_PAYLOAD_BYTES"]+0) ",\"sha256\":" (length(h)==64?jquote(h):"null") "}"}
AWK
    [ -z "$HASH" ] || printf '%s  %s\n' "$HASH" "$fn" >> "$S94_PRIVATE/checksums"
  done < "$S94_PRIVATE/payloads"
  protect_file "$OUT/manifest/files.jsonl"
  if [ -n "$HASH_TOOL" ]; then
    hash_file "$OUT/manifest/files.jsonl" || fail 'Falha no hash do manifesto.'
    printf '%s  manifest/files.jsonl\n' "$HASH" >> "$S94_PRIVATE/checksums"
    cp "$S94_PRIVATE/checksums" "$OUT/manifest/SHA256SUMS"
    protect_file "$OUT/manifest/SHA256SUMS"
  fi
}

. "$DISCOVERY_LIB" || fail 'Biblioteca de descoberta inválida; recolha não iniciada.'
for operation in report_file_allowed discovery_add_root discovery_path_in_roots discovery_signal discovery_unlocated discovery_runtime discovery_lookup_file discovery_lifecycle discovery_scan_directory discovery_scan_roots discovery_classify discover_components selected_role_applies confirm_discovered_components collect_discovered_files export_discovered_components; do
  command -v "$operation" >/dev/null 2>&1 || fail 'Biblioteca de descoberta incompleta; recolha não iniciada.'
done
SELECTED_ROLES=$ROLES
# Preserve the operator's declaration separately from discovery additions.
# The generic Grid selector accompanies a precise controller/node choice but
# is not an additional tier name for the report.
DECLARED_ROLES=
for declared_role in $(printf '%s' "$SELECTED_ROLES" | tr ',' ' '); do
  case $declared_role in
    grid) case ,$SELECTED_ROLES, in *,grid-control,*|*,grid-execution,*) continue;; esac;;
  esac
  DECLARED_ROLES=${DECLARED_ROLES:+$DECLARED_ROLES,}$declared_role
done
discover_components || fail 'Descoberta interrompida; recolha não iniciada.'
case $METAPARMS_STATUS in
  loaded)
    event metadata_connection completed literal_metaparms_loaded "$METAPARMS_FILE"
    scalar_fact metadata collection.metadata_connection_source "$METAPARMS_FILE" "$METAPARMS_FILE" 'literal OPTIONS; credentials excluded' confirmed file_configuration;;
  ambiguous|invalid_or_unreadable|changed_or_unreadable)
    event metadata_connection partial "$METAPARMS_STATUS" "${METAPARMS_FILE:-metaparms.sas}";;
esac
confirm_discovered_components || fail 'Não foi possível confirmar o âmbito; recolha não iniciada.'
scalar_fact system collection.server_label "$SERVER_LABEL" operator_prompt server_label confirmed manual_user
scalar_fact system collection.roles "$DECLARED_ROLES" operator_prompt 'roles; operator selection before discovery' confirmed manual_user
[ -z "$REPORT_CUSTOM_CHANGES" ] || scalar_fact system report.custom_changes "$REPORT_CUSTOM_CHANGES" operator_prompt 'custom_changes; scope=this_host; owner declaration' confirmed manual_user
[ -z "$REPORT_GROUP_PURPOSES" ] || scalar_fact system report.group_purposes "$REPORT_GROUP_PURPOSES" operator_prompt 'group_purposes; scope=this_host; owner declaration' confirmed manual_user
[ -z "$SUPPORT_ENTITLEMENT" ] || FACT_HOST= scalar_fact system support.entitlement_confirmed "$SUPPORT_ENTITLEMENT" operator_prompt 'support_entitlement; scope=environment; owner declaration, not contract validation' confirmed manual_user
for engagement_field in dates customer_contacts sas_contacts preparation_summary collaboration_and_migration scope; do
  case $engagement_field in
    dates) engagement_value=$ENGAGEMENT_DATES;; customer_contacts) engagement_value=$CUSTOMER_CONTACTS;;
    sas_contacts) engagement_value=$SAS_CONTACTS;; preparation_summary) engagement_value=$ENGAGEMENT_PREPARATION;;
    collaboration_and_migration) engagement_value=$ENGAGEMENT_COLLABORATION;; scope) engagement_value=$ENGAGEMENT_SCOPE;;
  esac
  if [ -n "$engagement_value" ]; then
    FACT_HOST= scalar_fact system "engagement.$engagement_field" "$engagement_value" operator_prompt "engagement.$engagement_field; scope=environment; supplied by operator" confirmed manual_user
  else
    case $engagement_field in
      customer_contacts|sas_contacts) event "engagement.$engagement_field" not_applicable 'Participants not supplied; confirm names and roles with the project team.' operator_prompt;;
    esac
  fi
done
if [ -n "$DOCUMENT_AUTHOR" ]; then
  FACT_HOST= scalar_fact system document.author "$DOCUMENT_AUTHOR" operator_prompt 'document_author; scope=report; supplied by operator' confirmed manual_user
else
  if [ "$REPORT_IDENTITY_APPLICABLE" = yes ]; then event document.author not_applicable optional_not_supplied; fi
fi
FACT_HOST= scalar_fact system document.collection_date "${STARTED%%T*}" 'date -u +%Y-%m-%dT%H:%M:%SZ' 'collection_start_utc; default report month; visual review required' confirmed collection_execution
if [ -n "$CUSTOMER_WEBSITE" ]; then
  FACT_HOST= scalar_fact system identity.customer_website "$CUSTOMER_WEBSITE" operator_prompt 'customer_website; purpose=report_logo_lookup' confirmed manual_user
else
  if [ "$REPORT_IDENTITY_APPLICABLE" = yes ]; then event identity.customer_website not_applicable optional_not_supplied operator_prompt; fi
fi
# This is an environment-wide operator assertion, never a host-count inference.
if [ -n "$DEPLOYMENT_TYPE" ]; then
  FACT_HOST= scalar_fact system deployment.type "$DEPLOYMENT_TYPE" operator_prompt "$DEPLOYMENT_LOCATOR" confirmed manual_user
else
  event deployment.type not_applicable 'No operator override; deployment will be evaluated from consolidated evidence at the report workstation.' operator_prompt
fi
for pair in sas_home config_root depot plan; do
  case $pair in sas_home) pv=$SAS_HOME; pk=home;; config_root) pv=$CONFIG_ROOT; pk=config;; depot) pv=$DEPOT; pk=depot;; plan) pv=$PLAN; pk=plan;; esac
  if [ -z "$pv" ]; then
    case $pair in
      depot|plan)
        if [ "$REPORT_IDENTITY_APPLICABLE" = no ]; then event "selected_path.$pair" not_applicable outside_selected_metadata_tier
        else event "selected_path.$pair" not_applicable optional_not_supplied; fi;;
      *) event "selected_path.$pair" not_applicable optional_not_supplied;;
    esac
    continue
  fi
  ps=confirmed
  if [ -n "$pv" ] && ! readable_dir "$pv" && ! readable_file "$pv"; then ps=not_found; event selected_path not_available missing_or_unreadable "$pv"; fi
  if [ "$OFFLINE" = yes ]; then scalar_fact sas_installation collection.input_roots.$pair "$pv" operator_prompt "$pair; offline input path, not installed path" "$ps" manual_user
  else scalar_fact sas_installation sas.paths.$pk "$pv" operator_prompt "$pair; operator-selected path, availability recorded" "$ps" manual_user; fi
done
if [ "$OFFLINE" = no ] && [ -n "$SAS_EXE" ]; then
  if readable_executable "$SAS_EXE"; then
    scalar_fact sas_installation sas.paths.executable "$SAS_EXE" "$SAS_EXE" 'selected launcher; regular, readable and executable; symlinks permitted only for launch' confirmed live_system
  fi
fi
if [ "$OFFLINE" = no ]; then
  if [ "$SAS_CONFIG_SET" = yes ] && [ -n "$SAS_CONFIG" ]; then
    config_state=not_found
    readable_file "$SAS_CONFIG" && config_state=confirmed
    scalar_fact sas_installation sas.paths.batch_config "$SAS_CONFIG" "$SAS_CONFIG" "$SAS_CONFIG_SELECTION batch configuration; readability only, not proof of active server configuration" "$config_state" live_system
  fi
  printf '%s\n' "$SAS_HOMES" | while IFS= read -r summary_home; do
    [ -n "$summary_home" ] || continue
    hotfix_path=$summary_home/InstallMisc/HotFixes
    hotfix_state=not_found
    readable_dir "$hotfix_path" && hotfix_state=confirmed
    scalar_fact sas_installation sas.paths.hotfix_directory "$hotfix_path" "$hotfix_path" 'directory existence/read/search access only; not proof of installed hotfixes' "$hotfix_state" live_system
    [ "$SAS_REQUIRED" = yes ] || continue
    for config_kind in foundation_config foundation_nls_config; do
      case $config_kind in
        foundation_config) foundation_cfg=$summary_home/SASFoundation/9.4/sasv9.cfg;;
        foundation_nls_config) foundation_cfg=$summary_home/SASFoundation/9.4/nls/en/sasv9.cfg;;
      esac
      foundation_state=not_found
      readable_file "$foundation_cfg" && foundation_state=confirmed
      scalar_fact sas_installation sas.paths.$config_kind "$foundation_cfg" "$foundation_cfg" 'Foundation configuration candidate; readability only, not active server configuration' "$foundation_state" live_system
    done
  done
fi
if [ -n "$META_HOST" ]; then
  if [ "$METAPARMS_STATUS" = loaded ]; then
    scalar_fact metadata collection.metadata_account_type "$ACCOUNT_TYPE" "$METAPARMS_FILE" 'configured account; privilege level not inferred' confirmed file_configuration
  else scalar_fact metadata collection.metadata_account_type "$ACCOUNT_TYPE" operator_prompt metadata_account_type confirmed manual_user; fi
fi
say 'A recolher Linux e hardware...'
collect_linux
say 'A gerar o Deployment Registry...'
collect_registry
say 'A inventariar configurações e logs...'
collect_files
collect_accounts
say 'A executar as consultas SAS disponíveis...'
collect_sas
collect_grid
export_discovered_components
ARCHIVE_KIND=tar
if has gzip; then ARCHIVE_KIND=tar.gz; else event compression not_available gzip_missing_using_plain_tar; fi
[ -n "$HASH_TOOL" ] || event integrity not_available sha256_tool_missing_sizes_only
has tar || { ARCHIVE_KIND=directory; event packaging not_available tar_missing_results_directory_retained; }
finalize
ARCHIVE=
if has tar; then
  PRIVATE_ARCHIVE=$S94_PRIVATE/result.tar
  : > "$PRIVATE_ARCHIVE"; protect_file "$PRIVATE_ARCHIVE"
  if tar -cf "$PRIVATE_ARCHIVE" -C "$OUTPUT_ROOT" "$COLLECTION_ID" 2> "$S94_PRIVATE/tar.err"; then
    if [ "$ARCHIVE_KIND" = tar.gz ]; then
      : > "$PRIVATE_ARCHIVE.gz"; protect_file "$PRIVATE_ARCHIVE.gz"
      if gzip -c "$PRIVATE_ARCHIVE" > "$PRIVATE_ARCHIVE.gz" 2> "$S94_PRIVATE/gzip.err"; then rm -f "$PRIVATE_ARCHIVE"; PRIVATE_ARCHIVE=$PRIVATE_ARCHIVE.gz
      else
        rm -f "$PRIVATE_ARCHIVE.gz"; ARCHIVE_KIND=tar
        event compression failed gzip_failed_plain_tar_retained
        finalize
        tar -cf "$PRIVATE_ARCHIVE" -C "$OUTPUT_ROOT" "$COLLECTION_ID" 2> "$S94_PRIVATE/tar.err" || PRIVATE_ARCHIVE=
      fi
    fi
    if [ -n "$PRIVATE_ARCHIVE" ]; then
      # Publish only an already-private archive; inherited ACLs cannot expose it while it is written.
      ARCHIVE=$OUTPUT_ROOT/$COLLECTION_ID.$ARCHIVE_KIND
      if [ -e "$ARCHIVE" ] || [ -L "$ARCHIVE" ] || ! mv "$PRIVATE_ARCHIVE" "$ARCHIVE"; then
        ARCHIVE=; ARCHIVE_KIND=directory
        event packaging failed archive_publish_failed_results_directory_retained; finalize
      fi
    else
      ARCHIVE_KIND=directory
      event packaging failed tar_retry_failed_results_directory_retained; finalize
    fi
  else
    ARCHIVE_KIND=directory
    event packaging failed tar_failed_results_directory_retained; finalize
  fi
fi
section 'Recolha terminada'
awk -v mode=status_console -f "$HUMAN_AWK" "$OUT/validation/report.json"
say ''
say "Pacote: ${ARCHIVE:-não criado; utilizar a pasta de resultados}"
say ''
say "Pasta de resultados: $OUT"
say ''
say "Relatório legível: $OUT/reports/RELATORIO_RECOLHA.txt"
exit 0
