# POSIX awk parsers for fixed, read-only Linux probes. Load sas94_json.awk first.
function sval(s) { return safe(s) ? jquote(s) : "null" }
function fact(k,v,loc,n,st) { emit(k,v,st ? st : "confirmed","live_system",loc,n) }
function scalar(k,v,loc,n) { fact(k,sval(v),loc,n,safe(v) && v!="" ? "confirmed" : "not_found") }
function addrow(row) { rows=(rows) (rows!="" ? "," : "") row; count++ }
function trim(s) { sub(/^[ \t]+/,"",s); sub(/[ \t\r]+$/,"",s); return s }
BEGIN {
  if((mode=="ip" || mode=="interfaces") && ENVIRON["S94_LINKS_FILE"]!="") {
    while((getline linkrow < ENVIRON["S94_LINKS_FILE"])>0) {
      fields=split(linkrow,links," "); name=links[2]; sub(/:$/,"",name); sub(/@.*/,"",name)
      for(li=3;li<fields;li++) { if(links[li]=="link/ether") linkmac[name]=links[li+1]; if(links[li]=="state") linkstate[name]=links[li+1] }
    }
    close(ENVIRON["S94_LINKS_FILE"])
  }
  if(mode=="processes" && ENVIRON["S94_PROCESS_LINKS"]!="") {
    while((getline pl < ENVIRON["S94_PROCESS_LINKS"])>0) {pid=pl;sub(/\t.*/,"",pid);sub(/^[^\t]*\t/,"",pl);if(pid~/^[0-9]+$/) proc_exe[pid]=pl}
    close(ENVIRON["S94_PROCESS_LINKS"])
  }
  if (mode=="scalar") {
    emit(ENVIRON["S94_KEY"],sval(ENVIRON["S94_VALUE"]),safe(ENVIRON["S94_VALUE"])?ENVIRON["S94_STATUS"]:"not_found",ENVIRON["S94_CLASS"],ENVIRON["S94_LOCATOR"],0)
    exit
  }
}
mode=="os" && /^[A-Z_]+=/ {
  key=$0; sub(/=.*/,"",key); val=substr($0,length(key)+2); gsub(/^['"]|['"]$/,"",val)
  if (key=="PRETTY_NAME" || key=="NAME" || key=="VERSION_ID") os[key]=val
}
mode=="cpu" && /:/ {
  k=$0; sub(/:.*/,"",k); k=trim(k); v=$0; sub(/^[^:]*:/,"",v); v=trim(v)
  if (k=="processor") { current=v; logical++ }
  if (k=="physical id") { socket[current]=v; sockets[v]=1 }
  if (k=="core id") core[current]=v
  if (k=="model name" && model=="") model=v
  if (k=="cpu MHz" && mhz=="") mhz=v
}
mode=="lscpu" && /:/ {
  k=$0; sub(/:.*/,"",k); k=trim(k); v=$0; sub(/^[^:]*:/,"",v); v=trim(v)
  if(k=="Model name") scalar("system.cpu.model",v,"Model name",NR)
  if(k=="Hypervisor vendor") scalar("system.hypervisor",v,"Hypervisor vendor",NR)
  if(k=="Virtualization type") scalar("system.virtualization_type",v,"Virtualization type",NR)
}
mode=="memory" && /^MemTotal:[ \t]+[0-9]+[ \t]+kB/ { fact("system.memory_bytes",sprintf("%.0f",$2*1024),"MemTotal",NR); memory_seen=1 }
mode=="depot" && NR==1 && $1~/^[0-9]+$/ { emit("sas.paths.depot_size_bytes","{\"allocated_bytes\":" sprintf("%.0f",$1*1024) ",\"logical_bytes\":null,\"complete\":true}","confirmed","live_system","du allocated KiB converted to bytes; not minimum required disk space",NR) }
mode=="depot_human" && NR==1 && NF>=2 && $1~/^[0-9]+(\.[0-9]+)?[KMGTPEZY]?$/ { depot_human=$1 }
mode=="df" && NR==1 { df_has_type=($2=="Type") }
mode=="df" && NR>1 && NF>=6 {
  off=df_has_type
  if ($(2+off)~/^[0-9]+$/ && $(3+off)~/^[0-9]+$/ && $(4+off)~/^[0-9]+$/) {
    mount=$(6+off); for(i=7+off;i<=NF;i++) mount=mount " " $i
    addrow("{\"source\":" sval($1) ",\"filesystem_type\":" (off?sval($2):"null") ",\"size_bytes\":" sprintf("%.0f",$(2+off)*1024) ",\"used_bytes\":" sprintf("%.0f",$(3+off)*1024) ",\"available_bytes\":" sprintf("%.0f",$(4+off)*1024) ",\"capacity_percent\":" sval($(5+off)) ",\"mount_point\":" sval(mount) "}")
  }
}
mode=="ip" && $1~/^[0-9]+:$/ && ($3=="inet" || $3=="inet6") {
  split($4,ip,"/")
  iface=$2; sub(/@.*/,"",iface)
  addrow("{\"interface\":" sval($2) ",\"family\":" sval($3) ",\"address\":" sval(ip[1]) ",\"prefixlen\":" (ip[2]~/^[0-9]+$/?ip[2]:"null") ",\"mac_address\":" (iface in linkmac?sval(linkmac[iface]):"null") ",\"state\":" (iface in linkstate?sval(linkstate[iface]):"null") "}")
}
mode=="interfaces" && /:/ { v=$0; sub(/:.*/,"",v); v=trim(v); addrow("{\"interface\":" sval(v) ",\"address\":null}") }
mode=="ss" && NF>=6 {
  address=$5; port=address; sub(/^.*:/,"",port); sub(/:[^:]*$/,"",address)
  addrow("{\"protocol\":" sval($1) ",\"state\":" sval($2) ",\"address\":" sval(address) ",\"port\":" sval(port) "}")
}
mode=="processes" && $1~/^[0-9]+$/ && $2~/^[0-9]+$/ && tolower($4)~/(sas|java|httpd|postgres|lim$|res$|mbatchd|mbschd|sbatchd|jfd)/ {
  addrow("{\"pid\":" $1 ",\"parent_pid\":" $2 ",\"user\":" sval($3) ",\"name\":" sval($4) ",\"executable\":" ($1 in proc_exe?sval(proc_exe[$1]):"null") "}")
}
mode=="passwd" {
  split($0,p,":")
  if (p[3]~/^[0-9]+$/ && p[4]~/^[0-9]+$/) addrow("{\"name\":" sval(p[1]) ",\"uid\":" p[3] ",\"gid\":" p[4] ",\"home\":" sval(p[6]) ",\"shell\":" sval(p[7]) "}")
}
mode=="group" {
  split($0,p,":")
  if (p[3]~/^[0-9]+$/) addrow("{\"name\":" sval(p[1]) ",\"gid\":" p[3] ",\"members_recorded\":" sval(p[4]) "}")
}
mode=="account_groups" {
  tab=index($0,"\t"); k=substr($0,1,tab-1); v=substr($0,tab+1)
  if (k=="account") os_account=v
  else if (k=="uid" && v~/^[0-9]+$/) os_uid=v
  else if (k=="primary_gid" && v~/^[0-9]+$/) os_primary=v
  else if (k=="complete") os_complete=(v=="yes")
  else if (k=="group_ids") {
    n=split(v,ids,/ +/)
    for(i=1;i<=n;i++) {
      if(ids[i]!~/^[0-9]+$/) { os_invalid=1; continue }
      if(!(ids[i] in os_ids)) {
        os_ids[ids[i]]=1
        if(os_count++<256) os_groups=(os_groups) (os_groups!=""?",":"") (ids[i]+0)
        else os_invalid=1
      }
    }
  }
}
mode=="service" && /^[A-Za-z]+=/ {
  k=$0; sub(/=.*/,"",k); v=substr($0,length(k)+2)
  if (k~/^(Id|ActiveState|SubState|UnitFileState|User|Group|FragmentPath|Requires|Wants|After)$/) service=(service) (service!=""?",":"") jquote(k) ":" sval(v)
  if (k=="ExecStart" && v~/path=/) { sub(/^.*path=/,"",v); sub(/;.*/,"",v); service=(service) (service!=""?",":"") "\"executable\":" sval(trim(v)) }
}
mode=="dependencies" && NF==3 { addrow("{\"package\":" sval($1) ",\"version\":" sval($2) ",\"architecture\":" sval($3) "}") }
mode=="certificate" && /=/ {
  k=$0; sub(/=.*/,"",k); v=substr($0,length(k)+2)
  if (tolower(k)~/^(subject|issuer|serial|notbefore|notafter|sha256 fingerprint|sha256 fingerprint)$/) cert=(cert) (cert!=""?",":"") jquote(k) ":" sval(v)
}
mode=="lsid" {
  if ($0~/^My (cluster name|master name) is /) { k=$0; sub(/^My /,"",k); sub(/ is .*/,"",k); v=$0; sub(/^.* is /,"",v); addrow("{\"key\":" jquote(k) ",\"value\":" sval(v) "}") }
  else if ($0~/^(Platform LSF|IBM Spectrum LSF|LSF) [0-9]/) addrow("{\"key\":\"LSF version header\",\"value\":" sval($0) "}")
}
(mode=="pm_version" || mode=="pm_status") && NR<=200 && length($0)<=4096 && $0!="" {
  addrow("{\"line\":" NR ",\"text\":" sval($0) "}")
}
(mode=="bhosts" || mode=="bqueues") && NR==1 { columns=NF; for(i=1;i<=NF;i++) headers[i]=$i; next }
(mode=="bhosts" || mode=="bqueues") && NR>1 && NR<=1001 && NF==columns {
  row=""; valid=1
  for(i=1;i<=NF;i++) { if(headers[i]!~/^[A-Z_][A-Z0-9_\/.]*$/) valid=0; row=(row) (row!=""?",":"") jquote(headers[i]) ":" sval($i) }
  if(valid) addrow("{" row "}")
}
END {
  if(mode=="depot_human") fact("sas.paths.depot_size_human",NR==1 && depot_human!=""?sval(depot_human):"null","du -sh first field; rounded allocated disk usage, not minimum required space",NR==1?1:0,NR==1 && depot_human!=""?"confirmed":"not_found")
  if(mode=="os") { scalar("system.os",os["PRETTY_NAME"]!=""?os["PRETTY_NAME"]:os["NAME"],"PRETTY_NAME/NAME",0); scalar("system.version",os["VERSION_ID"],"VERSION_ID",0) }
  if(mode=="cpu") {
    ns=0; nc=0; for(s in sockets) ns++
    socket_records=0; core_records=0; for(s in socket) socket_records++; for(c in core) core_records++
    physical_complete=(logical>0 && socket_records==logical && core_records==logical)
    for(c in core) if(c in socket) { ident=socket[c] SUBSEP core[c]; if(!(ident in cores)) { cores[ident]=1; nc++; per_socket[socket[c]]++ } }
    fact("system.cpu_count",ns && socket_records==logical?ns:"null","physical id",0,ns && socket_records==logical?"confirmed":"not_found")
    fact("system.cores",nc && physical_complete?nc:"null","physical id/core id",0,nc && physical_complete?"confirmed":"not_found")
    fact("system.logical_cpus",logical?logical:"null","processor records",0,logical?"confirmed":"not_found")
    scalar("system.processor_model",model,"model name",0); scalar("system.processor_mhz",mhz,"cpu MHz observed sample",0)
    row=""; for(s in per_socket) row=(row) (row!=""?",":"") jquote(s) ":" per_socket[s]
    fact("system.cores_per_socket",row!="" && physical_complete?"{" row "}":"null","physical id/core id unique pairs",0,row!="" && physical_complete?"confirmed":"not_found")
  }
  if(mode=="memory" && !memory_seen) fact("system.memory_bytes","null","MemTotal",0,"not_found")
  if(mode=="df") fact("system.filesystems","[" rows "]","df POSIX blocks converted from KiB",0,count?"confirmed":"not_found")
  if(mode=="ip" || mode=="interfaces") fact("system.interfaces","[" rows "]",mode=="ip"?"ip address":"/proc/net/dev interface names; addresses unavailable",0,count?"confirmed":"not_found")
  if(mode=="ss") fact("system.listeners","[" rows "]","OS listeners; not proof of SAS ownership",0,NR?"confirmed":"not_found")
  if(mode=="processes") fact("system.processes","[" rows "]","selected process names; arguments omitted",0,NR?"confirmed":"not_found")
  if(mode=="passwd") fact("system.accounts","[" rows "]","selected NSS account columns; password field omitted",0,count?"confirmed":"not_found")
  if(mode=="group") fact("system.groups","[" rows "]","selected OS groups; not SAS authorization",0,count?"confirmed":"not_found")
  if(mode=="account_groups") {
    complete=os_complete && !os_invalid && os_uid!="" && os_primary!="" && (os_primary in os_ids)
    fact("system.account_groups." os_account,"{\"account\":" sval(os_account) ",\"uid\":" (os_uid!=""?os_uid+0:"null") ",\"primary_gid\":" (os_primary!=""?os_primary+0:"null") ",\"group_ids\":[" os_groups "],\"groups_complete\":" (complete?"true":"false") "}","id UID, primary GID and complete group GID list; names resolved separately with getent group",0,os_uid!="" && os_primary!=""?"confirmed":"not_found")
  }
  if(mode=="service") emit("sas.services","{" service "}",service!=""?"confirmed":"not_found","live_system","selected systemd properties",0)
  if(mode=="dependencies") fact("system.dependencies","[" rows "]","selected package inventory; not compatibility certification",0,count?"confirmed":"not_found")
  if(mode=="certificate") emit("security.certificates","{" cert "}",cert!=""?"confirmed":"not_found","file_configuration","openssl x509 public certificate " ENVIRON["S94_CERT_INDEX"] "; no handshake performed",0)
  if(mode=="pm_version" || mode=="pm_status") emit("sas.grid","{\"probe\":" jquote(mode) ",\"records\":[" rows "]}",count?"confirmed":"not_found","live_system","read-only Process Manager query; literal response, not health certification",0)
  if(mode=="lsid" || mode=="bhosts" || mode=="bqueues") emit("sas.grid","{\"probe\":" jquote(mode) ",\"records\":[" rows "]}",count?"confirmed":"not_found","live_system","read-only LSF query",0)
}
