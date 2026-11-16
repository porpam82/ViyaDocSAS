# Human-readable views of collector-owned JSONL. POSIX awk; no source scripts
# are executed, and original configuration/credentials are never reopened.
BEGIN {
  report_dir=ENVIRON["S94_REPORT_DIR"]
  domain_files["system"]="SISTEMA.txt";domain_files["hardware"]="HARDWARE.txt"
  domain_files["network"]="REDE.txt";domain_files["services"]="SERVICOS.txt"
  domain_files["sas_installation"]="PRODUTOS_E_CAMINHOS_SAS.txt"
  domain_files["sas_session"]="RUNTIME_SAS.txt";domain_files["metadata"]="METADATA.txt"
  domain_files["logs"]="LOGS.txt";domain_files["security"]="SEGURANCA.txt";domain_files["grid"]="GRID.txt"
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
        if(e=="n")c="\n";else if(e=="t")c="\t";else if(e=="r")c=""
        else if(e=="b" || e=="f")c=" "
        else if(e=="u") {
          n=hex(substr(s,p,4));p+=4
          if(n>=55296 && n<=56319 && substr(s,p,2)=="\\u") {
            hi=n;n=hex(substr(s,p+2,4));p+=6;n=65536+(hi-55296)*1024+n-56320
          }
          c=n<32 || n==127 ? " " : utf8(n)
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
    while(p<=length(s) && substr(s,p,1)!~/[,}\] \t\r\n]/)p++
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
function state(s) {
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
    print "  Execuções: " phase_count[p] ". " (s=="completed"?"Processo terminou sem erro; resultados sujeitos à validação abaixo.":reason(phase_detail[p]))
    if(no_output[p])print "  Sem resultados da consulta. Esta informação falta para o documento."
    if(query_validation[p]!="")print "  Validação dos resultados: " state(query_validation[p]) "."
  }
}
function out(line,dest) {
  if(view_limited[dest])return
  if(view_bytes[dest]+length(line)+1>8388096) {
    print "[Vista em texto limitada a 8 MiB; consultar os registos técnicos para o restante conteúdo.]" >> dest
    view_limited[dest]=1;clipped++;return
  }
  print line >> dest;view_bytes[dest]+=length(line)+1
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
    pretty(v,prefix (prefix!=""?" / ":"") k,dest,depth+1)
    while(substr(raw,p,1)~/[ \t\r\n,]/ && p<=length(raw))p++
    if(substr(raw,p,1)~/[}\]]/)break
  }
}
function fact_text(line,dest,    k,s,src,v) {
  k=get(line,"key");s=get(line,"status");src=get(line,"source")
  out(k " [" state(s) "]",dest)
  out("Origem: " get(src,"file") " " get(src,"locator") " | linha: " get(src,"line"),dest)
  get(line,"value");v=jr
  pretty(v,"Valor",dest,0)
  out("",dest)
}
FILENAME~/\/collection[.]json$/ {identity=$0;next}
FILENAME~/\/validation\/report[.]json$/ {overall=get($0,"status");next}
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
  if(s=="failed") {
    failures++;failure[failures]=p ": " reason(d)
  }
  if(s=="partial") {
    k=p SUBSEP d
    if(!limit_count[k]++) {limit_order[++limits]=k;limit_label[k]=reason(d)}
  }
  next
}
FILENAME~/\/evidence\/files[.]jsonl$/ {
  path=get($0,"path");s=get($0,"status");d=get($0,"reason")
  if(substr(path,1,1)!="/") {missing_patterns++;next}
  n++;paths[n]=path;states[n]=s;reasons[n]=d
  content=get($0,"collected_content");projection=get(content,"path")
  if(projection!="") {
    extracted++;sub(/^.*\//,"",projection);sub(/-.*/,"",projection)
    human[n]="CONFIG_" projection ".txt"
  } else inventoried++
  if(s=="partial" || s=="not_available" || s=="failed")file_gaps++
  next
}
FILENAME~/\/collection\/[^/]+\/facts[.]jsonl$/ {
  domain=FILENAME;sub(/\/facts[.]jsonl$/,"",domain);sub(/^.*\//,"",domain)
  if(!(domain in domain_files))next
  if(FNR==1 && dest!="")close(dest)
  dest=report_dir "/" domain_files[domain]
  if(!domain_count[domain]++) {
    start_view(dest,"OBSERVAÇÕES RECOLHIDAS — " domain)
    out("Cada valor mantém a origem e o estado. Valores parciais exigem revisão.\n",dest)
  }
  fact_text($0,dest)
  next
}
FILENAME~/\/evidence\/configuration\/[0-9]+-.*[.]jsonl$/ {
  if(FNR==1) {
    if(dest!="")close(dest)
    base=FILENAME;sub(/^.*\//,"",base);sub(/-.*/,"",base)
    dest=report_dir "/CONFIG_" base ".txt"
    original=get(get($0,"source"),"file")
    start_view(dest,"EXTRATO TÉCNICO LEGÍVEL")
    out("Ficheiro de origem: " original,dest)
    out("Campos selecionados pelo Collector; não é uma cópia integral do ficheiro.",dest)
    out("Não comprova que os serviços estejam em funcionamento.\n",dest)
  }
  fact_text($0,dest)
  next
}
END {
  print "RELATÓRIO DA RECOLHA SAS 9.4"
  print "Cliente: " get(identity,"client")
  print "Ambiente: " get(identity,"environment")
  print "Servidor registado pelo Collector: " get(identity,"hostname")
  print "Data/hora UTC: " get(identity,"collected_utc")
  print "Collector: " get(identity,"collector_version")
  print "Recolha: " get(identity,"collection_id")
  print ""
  print "RESULTADO: " (overall=="completed"?"CONCLUÍDA":"PARCIAL — rever as falhas e lacunas antes de gerar o documento.")
  print "Este relatório descreve a extração de informação; não certifica o funcionamento do ambiente SAS."
  title("1. CONSULTAS SAS")
  if(connection!="")print "Ligação Metadata lida de: " connection "\nCredenciais não incluídas nos resultados.\n"
  phase("Metadata — servidores, bibliotecas e ligações","sas_metadata")
  print ""
  phase("Runtime — opções, bibliotecas locais e produtos SAS","sas_runtime")
  title("2. FICHEIROS DE ORIGEM")
  print "Entradas com caminho de origem: " n
  print "Com extrato técnico legível: " extracted
  print "Sem extrato de conteúdo: " inventoried
  print "Entradas parciais, indisponíveis ou com falha: " file_gaps
  print "Padrões de pesquisa sem ficheiro encontrado: " missing_patterns
  print "Estes números referem-se ao inventário; não são a contagem dos marcadores internos."
  print ""
  print "Na pasta deste relatório, os ficheiros CONFIG_*.txt mostram os valores técnicos"
  print "extraídos e a sua origem. A secção 5 indica qual corresponde a cada ficheiro SAS."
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
  if(clipped)print "- " clipped " vistas em texto atingiram 8 MiB; estão assinaladas nos respetivos ficheiros."
  title("4. COMO USAR ESTES RESULTADOS")
  print "- Configurações SAS/Web: consultar os extratos CONFIG_*.txt identificados abaixo."
  print "- Localizações de logs: provêm de configurações e do inventário; não são logs completos."
  print "- Metadata/Runtime: usar apenas os resultados efetivamente produzidos e validados."
  print "- Linux/hardware e restantes observações: consultar os ficheiros legíveis acima."
  print "- Produtos/licenças/plano dependem das fontes encontradas; presença não prova utilização."
  print "- Não foram copiados dados das tabelas nem alteradas configurações ou serviços SAS."
  print "- Conservar o pacote original para a geração do documento e rastreabilidade."
  title("5. ÍNDICE: FICHEIRO ORIGINAL → RESULTADO LEGÍVEL")
  for(i=1;i<=n;i++) {
    index_bytes+=length(paths[i])+length(reasons[i])+512
    if(index_bytes>7340032){print "Índice limitado; consulte reports/collected-files.txt para as restantes entradas.";break}
    print ""
    print i ". " paths[i]
    print "   Estado: " state(states[i])
    print "   " reason(reasons[i])
    print "   Conteúdo legível: " (human[i]!=""?human[i]:"não foi exportado um extrato")
  }
}
