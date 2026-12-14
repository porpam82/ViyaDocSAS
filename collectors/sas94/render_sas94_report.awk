# Human-readable views of collector-owned JSONL. POSIX awk; no source scripts
# are executed, and original configuration/credentials are never reopened.
BEGIN {
  if(mode!="status_summary" && mode!="status_console") {
  report_dir=ENVIRON["S94_REPORT_DIR"]
  collection_dir=ENVIRON["S94_COLLECTION_DIR"]
  if(collection_dir==""){collection_dir=report_dir;sub(/\/reports$/, "", collection_dir)}
  tree_index=collection_dir "/evidence/source-tree.jsonl"
  printf "%s", "" > tree_index;close(tree_index)
  domain_files["system"]="SISTEMA.txt";domain_files["hardware"]="HARDWARE.txt"
  domain_files["network"]="REDE.txt";domain_files["services"]="SERVICOS.txt"
  domain_files["sas_installation"]="PRODUTOS_E_CAMINHOS_SAS.txt"
  domain_files["sas_session"]="RUNTIME_SAS.txt";domain_files["metadata"]="METADATA.txt"
  domain_files["logs"]="LOGS.txt";domain_files["security"]="SEGURANCA.txt";domain_files["grid"]="GRID.txt"
  registry_files["current"]="DEPLOYMENT_REGISTRY_GERADO.txt"
  registry_files["all"]="DEPLOYMENT_REGISTRY_HISTORICO.txt"
  for(argument=1;argument<ARGC;argument++)
    if(ARGV[argument]~/\/collection\/sas_configuration\/components(-[0-9]+)?[.]jsonl$/)component_input=1
  }
}
function utf8(n) {
  if(n<128) return sprintf("%c",n)
  if(n<2048) return sprintf("%c%c",192+int(n/64),128+n%64)
  if(n<65536) return sprintf("%c%c%c",224+int(n/4096),128+int(n/64)%64,128+n%64)
  return sprintf("%c%c%c%c",240+int(n/262144),128+int(n/4096)%64,128+int(n/64)%64,128+n%64)
}
function hex(s,    i,n,c) {n=0;for(i=1;i<=length(s);i++){c=index("0123456789abcdef",tolower(substr(s,i,1)))-1;if(c<0)return -1;n=n*16+c}return n}
# token() leaves the decoded scalar in jt, raw container in jr, type in jk,
# and the next offset in jp. Object keys are read at their own nesting level.
function token(s,p,    start,c,e,n,hi,depth,q) {
  while(substr(s,p,1)~/[ \t\r\n]/ && p<=length(s)) p++
  start=p;c=substr(s,p,1);jt="";jk=c
  if(c=="\"") {
    p++
    while(p<=length(s)) {
      c=substr(s,p++,1)
      if(c=="\"")break
      if(c=="\\") {
        e=substr(s,p++,1)
        if(e=="n")c="\n";else if(e=="t")c="\t";else if(e=="r")c="\r"
        else if(e=="b")c="\b";else if(e=="f")c="\f"
        else if(e=="u") {
          n=hex(substr(s,p,4));p+=4
          if(n>=55296 && n<=56319 && substr(s,p,2)=="\\u") {
            hi=n;n=hex(substr(s,p+2,4));p+=6;n=65536+(hi-55296)*1024+n-56320
          }
          c=utf8(n)
        } else c=e
      }
      jt=jt c
    }
  } else if(c=="{" || c=="[") {
    depth=1;p++;q=0
    while(p<=length(s) && depth) {
      c=substr(s,p++,1)
      if(q) {if(c=="\\")p++;else if(c=="\"")q=0}
      else if(c=="\"")q=1
      else if(c=="{" || c=="[")depth++
      else if(c=="}" || c=="]")depth--
    }
  } else {
    while(p<=length(s) && index(",}] \t\r\n",substr(s,p,1))==0)p++
    jt=substr(s,start,p-start)
    if(jt=="null")jt=""
  }
  jr=substr(s,start,p-start);jp=p
}
function get(s,key,    p,k,v) {
  p=2
  while(p<length(s)) {
    token(s,p);k=jt;p=jp
    while(substr(s,p,1)~/[ \t\r\n:]/ && p<=length(s))p++
    token(s,p);v=jk=="{" || jk=="[" ? jr : jt;p=jp
    if(k==key)return v
    while(substr(s,p,1)~/[ \t\r\n,]/ && p<=length(s))p++
    if(substr(s,p,1)=="}")break
  }
  return ""
}
# Events and file inventory are operation records. Evidence findings are
# reported separately so projections cannot multiply the operation counter.
function operation_outcome(row,    s,d,o) {
  s=get(row,"status");d=get(row,"detail");if(d=="")d=get(row,"reason")
  if(s=="failed" || s=="error")return "FAILED"
  if(diagnostic_class(row)~/^(expected_exclusion|optional_omission)$/)return "SKIPPED"
  if(d~/^(explicitly_skipped|optional_not_supplied|operator_excluded_additional_component)$/)return "SKIPPED"
  if(s=="not_applicable")return "NOT_APPLICABLE"
  if(s=="completed" || s=="confirmed")return "SUCCESS"
  return "WARNING"
}
function diagnostic_class(row,    s,d) {
  s=get(row,"status");d=get(row,"detail");if(d=="")d=get(row,"reason")
  if(s=="failed" || s=="error")return "failure"
  if(d~/^(reference|historical_candidate|payload)_(subtree_not_inspected|content_not_interpreted_or_used_as_live_configuration)$/)return "expected_exclusion"
  if(d=="not_found_within_selected_roots_and_bounds;optional")return "optional_omission"
  if(d~/^(explicitly_skipped|optional_not_supplied|operator_excluded_additional_component)$/)return "operator_skip"
  if(s=="not_applicable")return "not_applicable"
  if(s=="completed" || s=="confirmed")return "success"
  return "significant_warning"
}
mode=="status_console" {console_report=$0;next}
mode=="status_summary" {
  if(FILENAME~/\/(validation\/events|evidence\/files)[.]jsonl$/) {
    outcome=operation_outcome($0);operation_counts[outcome]++;operations++
    diagnostic_counts[diagnostic_class($0)]++
    legacy_counts[get($0,"status")]++
  } else {
    s=get($0,"status")
    if(s=="error" || s=="failed")evidence_errors++
    else if(s=="conflict")evidence_conflicts++
    else if(s=="inferred" || s=="not_found" || s=="partial" || s=="not_available")evidence_warnings++
  }
  next
}
function summary_json(    names,n,i,k,counts,bad,diagnostics) {
  n=split("SUCCESS NOT_APPLICABLE SKIPPED WARNING FAILED",names," ");counts=""
  for(i=1;i<=n;i++) {k=names[i];counts=(counts) (i>1?",":"") "\"" k "\":" (operation_counts[k]+0)}
  n=split("failure significant_warning optional_omission expected_exclusion operator_skip not_applicable success",names," ");diagnostics=""
  for(i=1;i<=n;i++) {k=names[i];diagnostics=(diagnostics) (i>1?",":"") "\"" k "\":" (diagnostic_counts[k]+0)}
  bad=operation_counts["FAILED"]+operation_counts["WARNING"]+evidence_errors+evidence_conflicts+evidence_warnings
  print "{\"status\":\"" (bad?"partial":"completed") "\",\"outcome\":\"" (operation_counts["FAILED"]+evidence_errors?"FAILED":bad?"WARNING":"SUCCESS") "\",\"outcomes\":{" counts "},\"diagnostic_classes\":{" diagnostics "},\"informational_operations\":" (diagnostic_counts["optional_omission"]+diagnostic_counts["expected_exclusion"]) ",\"operations\":" (operations+0) ",\"effective_failures\":" (operation_counts["FAILED"]+0) ",\"evidence_findings\":{\"errors\":" (evidence_errors+0) ",\"conflicts\":" (evidence_conflicts+0) ",\"warnings\":" (evidence_warnings+0) "},\"status_markers\":{\"completed\":" (legacy_counts["completed"]+0) ",\"partial\":" (legacy_counts["partial"]+0) ",\"failed\":" (operation_counts["FAILED"]+0) ",\"not_available\":" (legacy_counts["not_available"]+0) ",\"not_applicable\":" (legacy_counts["not_applicable"]+0) "},\"scope\":\"One top-level event or file inventory record per count; nested projections excluded. Evidence findings separate. Raw exit codes retained. No operational acceptance performed.\"}"
}
function outcome_counts(row,    counts,n,names,i,findings,diagnostics) {
  counts=get(row,"outcomes");if(counts=="")return
  n=split("SUCCESS NOT_APPLICABLE SKIPPED WARNING FAILED",names," ")
  for(i=1;i<=n;i++)print names[i] ": " (get(counts,names[i])+0)
  diagnostics=get(row,"diagnostic_classes")
  if(diagnostics!="")print "Informação: " (get(diagnostics,"expected_exclusion")+0) " exclusões previstas; " (get(diagnostics,"optional_omission")+0) " fontes opcionais ausentes; " (get(diagnostics,"operator_skip")+0) " omissões selecionadas."
  findings=get(row,"evidence_findings")
  if(get(findings,"errors")+get(findings,"conflicts")+get(findings,"warnings")>0)
    print "Limitações dos factos: " (get(findings,"errors")+0) " erros; " (get(findings,"conflicts")+0) " conflitos; " (get(findings,"warnings")+0) " avisos."
}
function state(s) {
  if(s=="SUCCESS")return "recolhido"
  if(s=="NOT_APPLICABLE")return "não aplicável"
  if(s=="SKIPPED")return "não recolhido; motivo registado"
  if(s=="WARNING")return "aviso; requer revisão"
  if(s=="FAILED")return "falhou"
  if(s=="completed" || s=="confirmed")return "recolhido"
  if(s=="partial" || s=="inferred")return "parcial; requer revisão"
  if(s=="failed" || s=="error")return "falhou"
  if(s=="not_applicable")return "não aplicável"
  if(s=="not_available" || s=="not_found")return "não disponível"
  return s
}
function reason(s) {
  if(s=="sas_diagnostic_license")return "O diagnóstico SAS refere um problema de licença/SETINIT; validar a licença instalada."
  if(s=="sas_diagnostic_option")return "O diagnóstico SAS refere uma opção de arranque inválida ou não reconhecida."
  if(s=="sas_diagnostic_config")return "O diagnóstico SAS refere que não conseguiu abrir uma configuração."
  if(s=="sas_diagnostic_access")return "O diagnóstico SAS refere falta de acesso/permissões."
  if(s=="sas_diagnostic_libraries")return "O diagnóstico SAS refere uma biblioteca do sistema indisponível."
  if(s=="sas_diagnostic_disk")return "O diagnóstico SAS refere falta de espaço em disco."
  if(s=="sas_diagnostic_initialization")return "O SAS assinalou falha na inicialização."
  if(s=="sas_diagnostic_unidentified")return "Causa SAS não identificada pelas mensagens reconhecidas; requer diagnóstico local."
  if(s~/^sas_diagnostic_error_/) {sub(/^sas_diagnostic_error_/,"",s);return "O SAS registou o erro " s "; requer análise do programa/configuração."}
  if(s=="interpreted_allowlist_review_parse_status")return "Campos técnicos extraídos. Consulte o conteúdo legível indicado."
  if(s=="parser_reports_incomplete_or_unavailable_fields")return "Alguns campos não puderam ser interpretados; o extrato não representa todo o ficheiro."
  if(s=="metadata_only_not_read_or_executed")return "Apenas nome, localização e tamanho; conteúdo não copiado."
  if(s=="structured_output_limit" || s=="structured_output_file_limit")return "Limite de tamanho dos resultados atingido; há conteúdo técnico por recolher."
  if(s=="byte_limit_inventory_only")return "Limite de leitura atingido; apenas inventário do ficheiro."
  if(s=="no_supported_parser_for_component_configuration")return "Ficheiro identificado, mas sem interpretação suportada."
  if(s=="collected_content_export_limit_or_failure")return "Extrato incompleto ou não exportado; rever os limites de recolha."
  if(s=="original_copy_complete_parse_in_application")return "Ficheiro copiado integralmente; o conteúdo será analisado na aplicação."
  if(s=="original_copy_unavailable")return "Cópia integral não exportada; rever os eventos e limites da recolha."
  if(s=="missing_or_unreadable")return "Ficheiro ausente ou sem permissão de leitura."
  if(s=="operator_excluded_additional_component")return "Conteúdo excluído pela seleção do operador."
  if(s=="entry_limit")return "Limite de entradas da pesquisa atingido."
  if(s=="service_limit_256")return "Pesquisa limitada a 256 serviços Linux."
  if(s=="public_chain_limit_20")return "Leitura limitada a 20 certificados públicos por cadeia."
  if(s=="no_query_output_directory")return "O programa SAS não criou a pasta de resultados esperada."
  if(s=="timeout_or_output_limit")return "Tempo ou volume máximo da consulta atingido."
  if(s~/^command_exit_[0-9]+$/) {sub(/^command_exit_/,"",s);return "Comando terminou com código " s "."}
  if(s~/^not_found_within_selected_roots/)return "Não encontrado nas pastas e nos limites pesquisados."
  if(s~/outside_log_mtime/)return "Log fora da janela de datas, ou consulta de data indisponível."
  if(s~/payload|reference|historical_candidate/)return "Inventariado como conteúdo auxiliar, modelo ou histórico; não interpretado como configuração ativa."
  return "Rever o detalhe técnico: " s
}
function title(s) {print "";print s;print "------------------------------------------------------------"}
function phase(label,p,    s) {
  s=phase_status[p]
  if(s=="")print label ": não executado nesta recolha."
  else {
    print label ": " state(s) "."
    print "  Execuções: " phase_count[p] ". " (s=="completed"?"Processo terminou sem erro.":reason(phase_detail[p]))
    if(get(identity,"file_content")=="original")print "  Os resultados completos serão analisados e validados na aplicação."
    if(no_output[p])print "  Sem resultados da consulta. Esta informação falta para o documento."
    if(query_validation[p]!="")print "  Validação dos resultados: " state(query_validation[p]) "."
  }
}
function out(line,dest,    marker) {
  if(view_limited[dest])return
  if(view_bytes[dest]+length(line)+1>8388096 || readable_bytes+length(line)+1>134216704 ||
     (index(dest,collection_dir "/ficheiros/")==1 && tree_written+length(line)+1>67107840)) {
    marker="[Limite do conteúdo legível atingido; consultar os registos técnicos para o restante conteúdo.]"
    print marker >> dest;view_bytes[dest]+=length(marker)+1;readable_bytes+=length(marker)+1
    if(index(dest,collection_dir "/ficheiros/")==1)tree_written+=length(marker)+1
    view_limited[dest]=1;clipped++;return
  }
  print line >> dest;view_bytes[dest]+=length(line)+1;readable_bytes+=length(line)+1
  if(index(dest,collection_dir "/ficheiros/")==1)tree_written+=length(line)+1
}
function start_view(dest,line) {
  close(dest);printf "%s", "" > dest;view_bytes[dest]=0;view_limited[dest]=0
  out(line,dest)
}
function pretty(raw,prefix,dest,depth,    p,k,v,t,idx) {
  if(depth>12){out(prefix ": [estrutura profunda; consultar o extrato técnico]",dest);return}
  token(raw,1);t=jk
  if(t!="{" && t!="["){out(prefix ": " jt,dest);return}
  p=2;idx=0
  while(p<length(raw)) {
    if(t=="{") {
      token(raw,p);k=jt;p=jp
      while(substr(raw,p,1)~/[ \t\r\n:]/ && p<=length(raw))p++
    } else k="[" ++idx "]"
    token(raw,p);v=jr;p=jp
    pretty(v,(prefix) (prefix!=""?" / ":"") k,dest,depth+1)
    while(substr(raw,p,1)~/[ \t\r\n,]/ && p<=length(raw))p++
    if(index("}]",substr(raw,p,1))>0)break
  }
}
function command_text(raw,    p,result,sep,arg) {
  token(raw,1)
  if(jk!="[")return jt
  p=2;result="";sep=""
  while(p<length(raw)) {
    while(substr(raw,p,1)~/[ \t\r\n,]/ && p<=length(raw))p++
    if(substr(raw,p,1)=="]")break
    token(raw,p);arg=jt;p=jp
    if(arg!~/^[A-Za-z0-9_.\/:=+,-]+$/)arg=shellquote(arg)
    result=result sep arg;sep=" "
  }
  return result
}
function fact_text(line,dest,    k,s,src,v,path,command) {
  k=get(line,"key");s=get(line,"status");src=get(line,"source")
  out(k " [" state(s) "]",dest)
  path=get(src,"file");if(path=="")path=get(src,"path")
  if(path!="")out("Origem: " path " " get(src,"locator") " | linha: " get(src,"line"),dest)
  else {
    command=get(src,"command");if(command!="")command=command_text(jr)
    if(command!="")out("Comando: " command,dest)
    else out("Origem não registada.",dest)
    out("Resultado: " get(src,"locator") " | linha: " get(src,"line"),dest)
  }
  get(line,"value");v=jr
  if(k=="sas.configuration.source_text" && tolower(get(v,"value"))~/password|passwd|metapass|secret|token|credential|private.?key|authorization.?code|installation.?key|access.?key/)
    out("Texto integral excluído: conteúdo sensível.",dest)
  else pretty(v,"Valor",dest,0)
  out("",dest)
}
# Only collector-owned projections are read. Shell commands receive quoted
# paths, never configuration text, and never follow links in the output tree.
function shellquote(s) {gsub(/'/,"'\\''",s);return "'" s "'"}
function jsonquote(s,    i,c,r) {
  r="\""
  for(i=1;i<=length(s);i++) {
    c=substr(s,i,1)
    if(c=="\\" || c=="\"")r=r "\\" c
    else if(c=="\n")r=r "\\n";else if(c=="\r")r=r "\\r"
    else if(c=="\t")r=r "\\t";else r=r c
  }
  return r "\""
}
function safe_source(path,    count,parts,i) {
  if(path!~/^\// || path~/[[:cntrl:]\\]/ || path~/\/\// || path~/\/$/ || length(path)>3072)return 0
  count=split(path,parts,"/")
  for(i=2;i<=count;i++)if(parts[i]=="." || parts[i]==".." || length(parts[i])>240)return 0
  return count>1
}
function prepare_tree(path,    parts,count,i,dir,q) {
  if(path in original_payload)return 0
  count=split(path,parts,"/");dir=collection_dir
  # The private package root is provided by the collector. Each descendant is
  # tested before use, so a pre-existing link cannot redirect this exporter.
  if(system("test -d " shellquote(dir) " && test ! -L " shellquote(dir))!=0)return 0
  for(i=1;i<count;i++) {
    dir=dir "/" parts[i];q=shellquote(dir)
    if(!(dir in tree_directories)) {
      if(tree_directory_count>=4000)return 0
      if(system("test ! -L " q " && { test -d " q " || mkdir -m 700 " q "; } && chmod 700 " q)!=0)return 0
      tree_directories[dir]=1;tree_directory_count++
    }
  }
  if(tree_claimed[path])return 0
  q=shellquote(collection_dir "/" path)
  if(system("test ! -L " q " && { test ! -e " q " || test -f " q "; }")!=0)return 0
  tree_claimed[path]=1;return 1
}
function useful(line,    key,value) {
  key=get(line,"key");value=get(line,"value")
  return key!~/^collection[.]/ && key!="sas.configuration.unresolved" &&
         key!~/[.](assessment|parse_status)$/ && value!="" && value!="{}" && value!="[]"
}
function tree_start(filename,    relative) {
  tree_finish()
  relative=filename;sub(/^.*\/evidence\/configuration\//,"evidence/configuration/",relative)
  tree_projection=relative;tree_original=projection_source[relative]
  tree_useful=0;snapshot_count=0;snapshot_text="";tree_dest="";tree_path=""
  if(!safe_source(tree_original) || tree_written>=67107840 || readable_bytes>=134216704)return
  tree_path="ficheiros" tree_original ".extrato.txt"
  if(!prepare_tree(tree_path)){tree_path="";return}
  tree_dest=collection_dir "/" tree_path
  start_view(tree_dest,"EXTRATO TÉCNICO LEGÍVEL")
  out("Ficheiro de origem: " tree_original,tree_dest)
  out("Campos selecionados e filtrados pelo Collector; não é uma cópia integral.",tree_dest)
  out("Estado da leitura: " state(states[source_n[tree_original]]) "\n",tree_dest)
}
function snapshot_verified(dest,    command,digest,a,rc) {
  if(!hash_command_checked) {
    hash_command_checked=1
    if(system("command -v sha256sum >/dev/null 2>&1")==0)hash_command="sha256sum"
    else if(system("command -v shasum >/dev/null 2>&1")==0)hash_command="shasum -a 256"
    else if(system("command -v openssl >/dev/null 2>&1")==0)hash_command="openssl dgst -sha256"
  }
  if(hash_command=="")return 0
  command=hash_command " < " shellquote(dest) " 2>/dev/null"
  rc=(command | getline digest);close(command)
  if(rc!=1)return 0
  split(digest,a," ")
  if(hash_command~/^openssl/)digest=a[2];else digest=a[1]
  return tolower(digest)==tolower(snapshot_hash)
}
function tree_finish(    kind,label,original_dest,original_path,idx,verified) {
  if(tree_projection=="")return
  idx=source_n[tree_original];kind="not_exported";label="extrato não exportado; caminho indisponível ou limite de tamanho/pastas atingido"
  if(tree_dest!="") {
    kind=tree_useful?"partial_extract":"no_useful_content"
    label=tree_useful?"extrato parcial; campos selecionados":"sem valores úteis; apenas diagnóstico da leitura"
    if(!tree_useful)out("SEM VALORES ÚTEIS EXTRAÍDOS: os registos acima apenas explicam limitações da leitura.",tree_dest)
    close(tree_dest)
    original_path="ficheiros" tree_original
    if(!view_limited[tree_dest] && snapshot_count==1 && snapshot_complete=="true" && snapshot_encoding=="utf-8" &&
       snapshot_size~/^[0-9]+$/ && length(snapshot_text)==snapshot_size+0 &&
       source_size[tree_original]==snapshot_size && length(snapshot_hash)==64 &&
       snapshot_hash==source_hash[tree_original] &&
       tolower(snapshot_text)!~/password|passwd|metapass|secret|token|credential|private.?key|authorization.?code|installation.?key|access.?key/ &&
       tolower(tree_original)!~/\/metaparms[.]sas$/ && prepare_tree(original_path)) {
      original_dest=collection_dir "/" original_path
      printf "%s",snapshot_text > original_dest;close(original_dest)
      if(snapshot_verified(original_dest)) {
        system("rm -f " shellquote(tree_dest))
        tree_path=original_path;kind="complete_copy";label="cópia integral; bytes e SHA-256 verificados";verified=1;copied++
      } else system("rm -f " shellquote(original_dest))
    }
    if(!verified) {extracted++;if(!tree_useful)empty_extracts++}
    tree_total+=verified?length(snapshot_text):view_bytes[tree_dest]
  }
  if(!(tree_original in original_source)){human[idx]=tree_path;human_kind[idx]=label}
  print "{\"source\":" jsonquote(tree_original) ",\"projection\":" jsonquote(tree_projection) ",\"path\":" (tree_path!=""?jsonquote(tree_path):"null") ",\"kind\":" jsonquote(kind) ",\"useful_records\":" tree_useful+0 "}" >> tree_index
  close(tree_index);tree_projection="";tree_dest=""
}

# Registry extracts are generated command results. They never enter the tree
# of original files, and historical rows never become the current product list.
function registry_fact(line,    key,value,scope,src,command,home,status,dest) {
  key=get(line,"key");src=get(line,"source");command=get(src,"command")
  if(key=="sas.registry_generation") {
    value=get(line,"value");scope=get(value,"scope")
    if(scope!="current" && scope!="all")return
    home=get(value,"sas_home");if(home=="")home="SASHome não registada"
    status=get(value,"status");if(status=="")status=get(line,"status")
    if(!(home in registry_home_seen)) {
      registry_home_seen[home]=1;registry_home_order[++registry_home_count]=home
    }
    if((home SUBSEP scope) in registry_status && registry_status[home SUBSEP scope]!=status)
      registry_status[home SUBSEP scope]="conflict"
    else registry_status[home SUBSEP scope]=status
  } else {
    # Files from earlier exports remain in the general installation view with
    # their file provenance; they are never labelled as newly generated.
    if(get(src,"file")!="" || command=="" || index(command,"sas.tools.viewregistry.jar")==0)return
    if(key~/^sas[.]registry_history[.]/)scope="all"
    else if(key=="sas.products" || key=="sas.hotfixes" || key=="sas.paths.home" || key=="sas.maintenance")scope="current"
    else if(key=="collection.file_parse")scope=registry_scope[command]
    else return
    if(scope!="current" && scope!="all")return
  }
  if(command!="")registry_scope[command]=scope
  dest=report_dir "/" registry_files[scope]
  if(!registry_view_seen[scope]++) {
    start_view(dest,scope=="current"?"DEPLOYMENT REGISTRY — EXTRATO GERADO":"DEPLOYMENT REGISTRY — EXTRATO HISTÓRICO GERADO")
    out("Campos selecionados dos resultados do utilitário SAS nesta recolha.",dest)
    out("Não é uma cópia de DeploymentRegistry.txt existente na instalação.",dest)
    out(scope=="current"?"Âmbito: registo atual (execução sem -all).":"Âmbito: histórico devolvido por -all; não representa apenas os produtos atuais.",dest)
    out("O estado e a origem de cada execução constam dos registos abaixo.\n",dest)
  }
  fact_text(line,dest);close(dest)
}
function registry_state(home,scope,    value) {
  if(!((home SUBSEP scope) in registry_status))return "não executado"
  value=registry_status[home SUBSEP scope]
  if(value=="conflict")return "estados divergentes; rever extrato"
  if(value=="")return "estado não registado"
  return state(value)
}
function registry_summary(    i,home) {
  if(!registry_home_count && !registry_view_seen["current"] && !registry_view_seen["all"])return
  print ""
  print "DEPLOYMENT REGISTRY"
  for(i=1;i<=registry_home_count && i<=50;i++) {
    home=registry_home_order[i]
    print "- SASHome: " home
    print "  Atual: " registry_state(home,"current") " | Histórico (-all): " registry_state(home,"all")
  }
  if(registry_home_count>50)print "Mostradas 50 de " registry_home_count " SASHome; restantes nos extratos."
  if(!registry_home_count)print "Registo de geração indisponível; consultar a origem nos extratos."
  if(registry_view_seen["current"])print (get(identity,"file_content")=="original"?"Detalhes da execução atual: reports/":"Extrato atual: reports/") registry_files["current"]
  if(registry_view_seen["all"])print (get(identity,"file_content")=="original"?"Detalhes da execução histórica: reports/":"Extrato histórico: reports/") registry_files["all"]
  print "Os extratos distinguem resultados gerados, falhas e campos parciais."
}
function generated_summary(    i) {
  if(!generated_count)return
  print ""
  print "ARTEFACTOS GERADOS NESTA RECOLHA: " generated_count
  for(i=1;i<=generated_count && i<=50;i++)print "- " generated_path[i] " | " generated_bytes[i] " bytes"
  if(generated_count>50)print "Mostrados 50 de " generated_count "; lista completa em evidence/original-files.jsonl."
  print "Conteúdo integral gerado por comandos; as referências acima não são ficheiros da instalação."
}
function remember_command(line,    path,folder,src,raw,p,command,stream) {
  path=get(line,"path");folder=path;sub(/\/[^\/]+$/,"",folder)
  if(!(folder in command_seen)) {
    command_seen[folder]=1;command_order[++command_count]=folder
    src=get(line,"source");raw=get(src,"command")
    # Raw capture stores one already shell-quoted argv string. Display that
    # string literally; do not quote the entire invocation a second time.
    token(raw,2);command=jt;p=jp
    while(substr(raw,p,1)~/[ \t\r\n]/ && p<=length(raw))p++
    if(substr(raw,p,1)!="]")command=command_text(raw)
    command_invocation[folder]=command;command_cwd[folder]=get(src,"cwd")
    command_probe[folder]=get(line,"probe");command_status[folder]=get(line,"status")
    command_exit[folder]=get(line,"exit_code")
  }
  stream=path;sub(/^.*\//,"",stream)
  command_stream[folder SUBSEP stream]=path
  command_size[folder SUBSEP stream]=get(line,"bytes")
}
function commands_report(    dest,i,folder,j,stream,key) {
  if(!command_count)return
  dest=report_dir "/COMANDOS.txt"
  start_view(dest,"COMANDOS E RESULTADOS COMPLETOS")
  out("Caminhos relativos à pasta da recolha. O conteúdo é analisado na aplicação.",dest)
  out("Um ficheiro vazio pode ser um resultado válido; consulte o código de saída.",dest)
  for(i=1;i<=command_count;i++) {
    folder=command_order[i]
    out("",dest);out(i ". " command_probe[folder],dest)
    out("Comando: " command_invocation[folder],dest)
    out("Diretoria de execução: " command_cwd[folder],dest)
    out("Estado: " state(command_status[folder]) " | Código de saída: " command_exit[folder],dest)
    for(j=1;j<=2;j++) {
      stream=j==1?"stdout.txt":"stderr.txt";key=folder SUBSEP stream
      if(key in command_stream)out(stream ": " command_stream[key] " (" command_size[key] " bytes)",dest)
      else out(stream ": não exportado; consultar os eventos da recolha.",dest)
    }
  }
  close(dest)
}

# Summarize discovered roots, not internal PostgreSQL databases or service health.
function remember_component(line,    value,type,path,name,group,key,status) {
  if(get(line,"key")!="sas.components")return
  value=get(line,"value");type=get(value,"type")
  if(type=="web_database" || type=="postgresql_data_server")group="data"
  else if(type=="application_context")group="context"
  else return
  path=get(get(value,"paths"),"root");name=get(value,"name")
  key=type SUBSEP path
  if(path=="")key=key SUBSEP get(value,"id") SUBSEP name
  status=get(value,"identification_status")
  if(key in component_name) {
    if(component_status[key]!=status)component_status[key]="conflict"
    return
  }
  if(name==""){name=path;sub(/^.*\//,"",name)}
  component_name[key]=name!=""?name:"nome não registado"
  component_path[key]=path!=""?path:"caminho não registado"
  component_status[key]=status
  component_count[group]++
  component_order[group SUBSEP component_count[group]]=key
}
function component_state(status) {
  if(status=="identified")return "identificado"
  if(status=="candidate")return "candidato; por confirmar"
  if(status=="conflict")return "identificação divergente; rever evidências"
  return "identificação não confirmada"
}
function component_group(group,label,    i,key,count) {
  count=component_count[group]+0
  print label ": " count
  for(i=1;i<=count && i<=50;i++) {
    key=component_order[group SUBSEP i]
    print "- " component_name[key] " | " component_path[key] " | " component_state(component_status[key])
  }
  if(count>50)print "  Mostrados 50 de " count "; restantes no inventário técnico de componentes."
}
function component_summary() {
  if(!component_input)return
  print ""
  print "COMPONENTES DE DADOS E CONTEXTOS SAS"
  print "Cobertura: nas raízes analisadas, não levantamento completo."
  component_group("data","Data servers encontrados (identificados ou candidatos)")
  component_group("context","Contextos de aplicação SAS encontrados")
  print "Número de bases internas não apurado. Serviços ativos não validados."
}

FILENAME~/\/collection[.]json$/ {identity=$0;next}
FILENAME~/\/validation\/report[.]json$/ {overall=get($0,"status");summary_record=$0;next}
FILENAME~/\/validation\/events[.]jsonl$/ {
  p=get($0,"probe");s=get($0,"status");d=get($0,"detail")
  if(p=="metadata_connection" && d=="literal_metaparms_loaded")connection=get($0,"source")
  if(p=="sas_metadata" || p=="sas_runtime") {
    if(d~/^command_(exit_[0-9]+|returned_zero)$/ || d=="timeout_or_output_limit") {
      phase_status[p]=s;phase_detail[p]=d;phase_count[p]++
    }
    if(d=="no_query_output_directory")no_output[p]=1
  }
  if(p~/^sas_(metadata|runtime)_validation$/){sub(/_validation$/,"",p);query_validation[p]=s}
  if(operation_outcome($0)=="FAILED") {
    failures++;failure[failures]=p ": " reason(d)
  }
  if(operation_outcome($0)=="WARNING") {
    k=p SUBSEP d
    if(!limit_count[k]++) {limit_order[++limits]=k;limit_label[k]=reason(d)}
  }
  next
}
FILENAME~/\/evidence\/files[.]jsonl$/ {
  path=get($0,"path");s=get($0,"status");d=get($0,"reason")
  if(substr(path,1,1)!="/") {missing_patterns++;next}
  n++;paths[n]=path;states[n]=s;reasons[n]=d;source_n[path]=n;source_hash[path]=get($0,"sha256");source_size[path]=get($0,"bytes")
  content=get($0,"collected_content");projection=get(content,"path")
  original=get($0,"original_content");original_path=get(original,"path")
  if(original_path!="") {
    original_payload[original_path]=1;original_source[path]=original_path
    human[n]=original_path;human_kind[n]="cópia integral original; análise posterior na aplicação"
    copied++;original_count++
  } else if(get($0,"content_status")=="sanitized") {
    human[n]=get(get($0,"sanitized_content"),"path")
    human_kind[n]="cópia sanitizada; análise posterior na aplicação"
    sanitized_count++
  } else if(projection!="") {
    projection_source[projection]=path
  } else inventoried++
  o=operation_outcome($0)
  if(o=="WARNING" || o=="FAILED")file_gaps++
  if(o=="FAILED") {failures++;failure[failures]=path ": " reason(d)}
  if(get($0,"outcome")!="")states[n]=o
  next
}
FILENAME~/\/evidence\/original-files[.]jsonl$/ {
  original_path=get($0,"path");original=get($0,"source");original_file=get(original,"file")
  original_payload[original_path]=1
  if(original_file!="")original_source[original_file]=original_path
  else if(get(original,"command")!="") {
    if(original_path~/^gerados\/comandos\/[0-9]+-[A-Za-z0-9_.-]+\/(stdout|stderr)[.]txt$/)remember_command($0)
    else {generated_count++;generated_path[generated_count]=original_path;generated_bytes[generated_count]=get($0,"bytes")}
  }
  next
}
FILENAME~/\/collection\/sas_configuration\/components(-[0-9]+)?[.]jsonl$/ {
  remember_component($0)
  next
}
FILENAME~/\/collection\/[^\/]+\/facts(-[0-9]+)?[.]jsonl$/ {
  domain=FILENAME;sub(/\/facts(-[0-9]+)?[.]jsonl$/,"",domain);sub(/^.*\//,"",domain)
  if(!(domain in domain_files))next
  if(FNR==1 && dest!="")close(dest)
  dest=report_dir "/" domain_files[domain]
  if(!domain_count[domain]++) {
    start_view(dest,"OBSERVAÇÕES RECOLHIDAS — " domain)
    out("Cada valor mantém a origem e o estado. Valores parciais exigem revisão.\n",dest)
  }
  fact_text($0,dest)
  if(domain=="sas_installation")registry_fact($0)
  next
}
FILENAME~/\/evidence\/configuration\/[0-9]+-.*[.]jsonl$/ {
  if(FNR==1) tree_start(FILENAME)
  if(useful($0))tree_useful++
  if(tree_dest!="") {
    if(get($0,"key")=="sas.configuration.source_text") {
      snapshot_count++;snapshot=get($0,"value")
      snapshot_text=get(snapshot,"value");snapshot_complete=get(snapshot,"complete")
      snapshot_size=get(snapshot,"bytes");snapshot_encoding=get(snapshot,"encoding")
      snapshot_hash=get(get($0,"source"),"sha256")
    }
    fact_text($0,tree_dest)
  }
  next
}
END {
  if(mode=="status_summary") {summary_json();exit}
  if(mode=="status_console") {
    print get(console_report,"status")=="completed"?"Estado: concluída.":"Estado: parcial — rever avisos e falhas antes de gerar o relatório."
    outcome_counts(console_report)
    print "Falhas efetivas de recolha: " (get(console_report,"effective_failures")+0)
    exit
  }
  tree_finish()
  commands_report()
  print "RELATÓRIO DA RECOLHA SAS 9.4"
  if(get(identity,"client")!="")print "Cliente: " get(identity,"client")
  print "Ambiente: " get(identity,"environment")
  print "Servidor registado pelo Collector: " get(identity,"hostname")
  print "Data/hora UTC: " get(identity,"collected_utc")
  print "Collector: " get(identity,"collector_version")
  print "Recolha: " get(identity,"collection_id")
  print ""
  print "RESULTADO: " (overall=="completed"?"CONCLUÍDA":"PARCIAL — rever as falhas e lacunas antes de gerar o documento.")
  if(original_count || get(identity,"file_content")=="original")print "Os ficheiros originais serão analisados na aplicação após importar o pacote."
  print "Este relatório descreve a extração de informação; não certifica o funcionamento do ambiente SAS."
  outcome_counts(summary_record)
  print "Contagens de operações; limitações dos factos constam de validation/report.json."
  title("1. CONSULTAS SAS")
  if(connection!="")print "Ligação Metadata lida de: " connection "\nDriver de ligação privado; não incluído no pacote.\n"
  phase("Metadata — servidores, bibliotecas e ligações","sas_metadata")
  print ""
  phase("Runtime — opções, bibliotecas locais e produtos SAS","sas_runtime")
  if(command_count)print "\nComandos registados: " command_count ". Comando, pasta, estado e stdout/stderr: reports/COMANDOS.txt"
  registry_summary()
  generated_summary()
  component_summary()
  title("2. FICHEIROS DE ORIGEM")
  print "Entradas com caminho de origem: " n
  print "Com extrato técnico legível: " extracted
  print "Com cópia integral: " copied
  print "Sem valores úteis extraídos: " empty_extracts
  print "Com cópia sanitizada: " sanitized_count+0
  print "Sem extrato de conteúdo: " n-extracted-copied-sanitized_count
  print "Entradas parciais, indisponíveis ou com falha: " file_gaps
  print "Padrões de pesquisa sem ficheiro encontrado: " missing_patterns
  print "Estes números referem-se ao inventário; não são a contagem dos marcadores internos."
  print ""
  print "A pasta ficheiros/ reproduz as pastas dos ficheiros de origem."
  if(original_count || get(identity,"file_content")=="original") {
    print "Contém fontes autorizadas. Distinga originais, cópias sanitizadas e projeções restritas."
    print "A secção 5 indica os ficheiros copiados e as lacunas. A análise é feita na aplicação."
  } else {
    print "*.extrato.txt contém campos selecionados; o nome original só é mantido para"
    print "uma cópia integral verificada. A secção 5 indica a correspondência e as lacunas."
  }
  print "Um ficheiro inventariado pode ter apenas nome/tamanho, sem conteúdo extraído."
  print ""
  print "Outras observações legíveis (ficheiros nesta mesma pasta):"
  split("system hardware network services sas_installation sas_session metadata logs security grid",order," ")
  for(i=1;i<=10;i++) {domain=order[i];if(domain_count[domain])print "- " domain_files[domain] ": " domain_count[domain] " observações; os estados constam do ficheiro."}
  title("3. FALHAS E LIMITES")
  if(!failures)print "Sem comandos/leituras assinalados como falhados nos eventos."
  for(i=1;i<=failures;i++)print "- " failure[i]
  if(failures)print "O código de saída, isoladamente, não identifica a causa do erro."
  for(i=1;i<=limits;i++){k=limit_order[i];print "- " limit_label[k] " Ocorrências: " limit_count[k] "."}
  if(clipped)print "- " clipped " vistas em texto atingiram o limite de conteúdo legível; estão assinaladas nos respetivos ficheiros."
  title("4. COMO USAR ESTES RESULTADOS")
  print "- Configurações SAS/Web: consultar ficheiros/ e o índice abaixo."
  if(original_count || get(identity,"file_content")=="original")print "- Importar o pacote completo na aplicação para interpretar os ficheiros originais."
  print "- Localizações de logs: provêm de configurações e do inventário; não são logs completos."
  print "- Metadata/Runtime: usar apenas os resultados efetivamente produzidos e validados."
  if(command_count)print "- Linux/hardware e restantes comandos: reports/COMANDOS.txt indica os resultados completos."
  else print "- Linux/hardware e restantes observações: consultar os ficheiros legíveis acima."
  print "- Produtos/licenças/plano dependem das fontes encontradas; presença não prova utilização."
  print "- Não foram copiados dados das tabelas nem alteradas configurações ou serviços SAS."
  print "- Conservar o pacote original para a geração do documento e rastreabilidade."
  title("5. ÍNDICE: FICHEIRO ORIGINAL → RESULTADO LEGÍVEL")
  for(i=1;i<=n;i++) {
    index_bytes+=length(paths[i])+length(reasons[i])+512
    if(index_bytes>7340032){print "Índice limitado; consulte reports/collected-files.txt para as restantes entradas.";break}
    print ""
    directory=paths[i];sub(/\/[^\/]*$/,"",directory)
    filename=paths[i];sub(/^.*\//,"",filename)
    print i ". Pasta original: " (directory!=""?directory:"/")
    print "   Ficheiro original: " filename
    print "   Estado da leitura: " state(states[i])
    print "   " reason(reasons[i])
    print "   Conteúdo: " (human_kind[i]!=""?human_kind[i]:"apenas inventário; sem conteúdo exportado")
    print "   Resultado (a partir da pasta da recolha): " (human[i]!=""?human[i]:"não exportado")
  }
}
