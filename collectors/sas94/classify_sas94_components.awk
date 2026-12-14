# POSIX awk component discovery over bounded, non-executable observations.
# Load sas94_json.awk first. This program never opens a discovered path.
#
# entry<TAB>root_kind<TAB>scan_root<TAB>file|directory|symlink<TAB>path
#      <TAB>status<TAB>bytes<TAB>sha256<TAB>parser<TAB>rule<TAB>roles[<TAB>lifecycle]
# outcome<TAB>path<TAB>status<TAB>reason[<TAB>sha256<TAB>bytes]
# hint<TAB>root<TAB>type<TAB>identified|candidate<TAB>file|command
#     <TAB>source<TAB>locator<TAB>sha256
# link<TAB>root-or-contained-path<TAB>process|service|endpoint<TAB>value
#     <TAB>file|command<TAB>source<TAB>locator<TAB>status<TAB>sha256
#
# mode=plan: path, parser, rule, roles, component_id, type, component_root
# mode=preview: id, type, role, root, identification_status, files_count
# mode=export: sas.components facts; outcomes describe collection, never health.
BEGIN {
    FS = OFS = "\t"
    if (mode == "") mode = "export"
    if (max_entries !~ /^[0-9]+$/ || max_entries < 1) max_entries = 10000
    if (max_components !~ /^[0-9]+$/ || max_components < 1) max_components = 512
    if (max_items !~ /^[0-9]+$/ || max_items < 1) max_items = 64
    if (max_array_bytes !~ /^[0-9]+$/ || max_array_bytes < 512) max_array_bytes = 6000
    if (max_record_bytes !~ /^[0-9]+$/ || max_record_bytes < 4096) max_record_bytes = 65536
    c_local = (ENVIRON["S94_OFFLINE"] == "yes" || host == "") ? "undetermined" : "local"
    if (c_local == "undetermined") host = ""
    c_init_types()
}

function c_init_types() {
    c_types["configuration_level"] = "all"
    c_types["application_context"] = "compute"
    c_types["metadata_server"] = "metadata"
    c_types["workspace_server"] = "workspace"
    c_types["pooled_workspace_server"] = "workspace"
    c_types["stored_process_server"] = "stored-process"
    c_types["batch_server"] = "compute"
    c_types["object_spawner"] = "object-spawner"
    c_types["connect_server"] = "compute"
    c_types["connect_spawner"] = "compute"
    c_types["olap_server"] = "compute"
    c_types["web_app_server"] = "middle-tier"
    c_types["web_server"] = "web"
    c_types["web_database"] = "middle-tier"
    c_types["postgresql_data_server"] = "custom"
    c_types["cache_locator"] = "middle-tier"
    c_types["jms_broker"] = "middle-tier"
    c_types["deployment_agent"] = "custom"
    c_types["scheduling_server"] = "compute"
    c_types["deployment_tester"] = "custom"
    c_types["remote_services"] = "middle-tier"
    c_types["information_retrieval_studio"] = "custom"
    c_types["environment_manager"] = "middle-tier"
    c_types["environment_manager_agent"] = "custom"
    c_types["sas_grid_server"] = "grid"
    c_types["process_manager"] = "grid"
    c_types["lsf_cluster"] = "grid"
    c_types["lsf_control"] = "grid-control,grid"
    c_types["lsf_execution"] = "grid-execution,grid"
    c_types["visual_analytics"] = "visual-analytics"
    c_types["vaar"] = "vaar"
    c_types["lasr_server"] = "lasr"
    c_types["sas_foundation"] = "all"
    c_types["unknown"] = "custom"
    c_named["metadataserver"] = "metadata_server"
    c_named["workspaceserver"] = "workspace_server"
    c_named["pooledworkspaceserver"] = "pooled_workspace_server"
    c_named["storedprocessserver"] = "stored_process_server"
    c_named["batchserver"] = "batch_server"
    c_named["objectspawner"] = "object_spawner"
    c_named["connectserver"] = "connect_server"
    c_named["connectspawner"] = "connect_spawner"
    c_named["olapserver"] = "olap_server"
    c_named["gridserver"] = "sas_grid_server"
    c_named["webserver"] = "web_server"
    c_named["webinfrastructureplatformdataserver"] = "web_database"
    c_named["advancedanalyticscommondataserver"] = "postgresql_data_server"
    c_named["decisionmanagercommondatasvr"] = "postgresql_data_server"
    c_named["cachelocator"] = "cache_locator"
    c_named["jmsbroker"] = "jms_broker"
    c_named["activemq"] = "jms_broker"
    c_named["geode"] = "cache_locator"
    c_named["schedulingserver"] = "scheduling_server"
    c_named["deploymenttesterserver"] = "deployment_tester"
    c_named["remoteservices"] = "remote_services"
    c_named["sasinformationretrievalstudioforsas"] = "information_retrieval_studio"
    c_named["sasenvironmentmanager"] = "environment_manager"
    c_named["sasenvironmentmanageragent"] = "environment_manager_agent"
    c_named["sasdeploymentagent"] = "deployment_agent"
    c_named["sasvisualanalytics"] = "visual_analytics"
    c_named["sasvisualanalyticsadministrator"] = "vaar"
    c_named["visualanalyticsadministrator"] = "vaar"
    c_named["sasvisualanalyticsadministrationandreporting"] = "vaar"
    c_named["vaar"] = "vaar"
    c_named["lasr"] = "lasr_server"
    c_named["lasrserver"] = "lasr_server"
    c_named["saslasranalyticserver"] = "lasr_server"
}

function c_scalar(s) { return safe(s) && s !~ /[\001-\037\177]/ && length(s) <= 4096 }
function c_path(s) { return c_scalar(s) && s ~ /^\// && s !~ /\/\/|\/\.\.?($|\/)/ && (s == "/" || s !~ /\/$/) }
function c_inside(path, root) { return path == root || (root != "" && index(path, root == "/" ? "/" : root "/") == 1) }
function c_base(path,    s) { s = path; sub(/^.*\//, "", s); return s }
function c_parent(path,    s) { s = path; sub(/\/[^\/]*$/, "", s); return s == "" ? "/" : s }
function c_q(s) { return safe(s) && s !~ /[\001-\037\177]/ ? jquote(s) : "null" }
function c_hash(s) { return length(s) == 64 && s ~ /^[0-9a-fA-F]+$/ ? jquote(tolower(s)) : "null" }
function c_container(type) { return type == "configuration_level" || type == "application_context" }
function c_valid_mode(value) { return value ~ /^(inventory|cfg|xml|properties|response|registry_text|sid|sas|log|pam|grid|certificate|httpd|postgresql|pg_hba|pg_ident|limits|nsswitch|shell_env|startup|service_control|java_wrapper|deployment_backup)$/ }
function c_valid_lifecycle(value) { return value ~ /^(runtime|reference|historical_candidate|payload)$/ }
function c_status(value) { return value ~ /^(completed|partial|failed|not_available|not_applicable)$/ }
function c_usable(i) { return c_ekind[i] != "symlink" && c_estatus[i] !~ /^(failed|not_available|denied|excluded)$/ }
function c_alias(value) {
    if (value == "grid-control") return "lsf_control"
    if (value == "grid-execution") return "lsf_execution"
    if (value == "grid") return "lsf_cluster"
    if (value == "lasr") return "lasr_server"
    if (value == "object-spawner") return "object_spawner"
    return value
}
function c_state_alias(value) {
    if (value == "confirmed") return "completed"
    if (value == "inferred") return "partial"
    if (value == "not_found") return "not_available"
    if (value == "error") return "failed"
    return value
}

{
    if (length($0) > 32768 || ++c_input_count > max_entries * 5) { c_bad++; next }
    c_row_ok = 1
    for (c_i = 1; c_i <= NF; c_i++) if (!c_scalar($c_i)) c_row_ok = 0
    if (!c_row_ok) { c_bad++; next }
    if ($1 == "entry") {
        if (NF < 6 || NF > 12 || !c_path($3) || !c_path($5) || !c_inside($5, $3) || $4 !~ /^(file|directory|symlink)$/ || ($12 != "" && !c_valid_lifecycle($12))) { c_bad++; next }
        c_life = $12 == "" ? "runtime" : $12
        c_scopes[$2 SUBSEP $3] = 1
        if ($5 in c_entry) {
            c_i = c_entry[$5]
            # Repeated overlapping scans do not duplicate file ownership. The
            # most specific confirmed scan root supplies its original boundary.
            if (length($3) > length(c_scan[c_i])) { c_scan[c_i] = $3; c_rootkind[c_i] = $2 }
            if (c_parser[c_i] == "" && c_valid_mode($9)) { c_parser[c_i] = $9; c_rule[c_i] = $10; c_roles[c_i] = $11 }
            # An overlapping generic root cannot promote a deferred template or
            # payload into active configuration. The restrictive policy wins.
            if (c_lifecycle[c_i] == "runtime" && c_life != "runtime") c_lifecycle[c_i] = c_life
            next
        }
        if (c_entries >= max_entries) { c_entry_omitted++; next }
        c_i = ++c_entries; c_entry[$5] = c_i
        c_rootkind[c_i] = $2; c_scan[c_i] = $3; c_ekind[c_i] = $4; c_epath[c_i] = $5
        c_estatus[c_i] = $6; c_ebytes[c_i] = $7; c_ehash[c_i] = $8
        c_lifecycle[c_i] = c_life
        c_parser[c_i] = c_valid_mode($9) ? $9 : ""; c_rule[c_i] = $10; c_roles[c_i] = $11
    } else if ($1 == "outcome") {
        if (NF < 4 || NF > 6 || !c_path($2) || !c_status($3)) { c_bad++; next }
        c_out_status[$2] = $3; c_out_reason[$2] = $4
        c_out_hash[$2] = $5; c_out_bytes[$2] = $6
    } else if ($1 == "hint") {
        c_hint_type = c_alias($3)
        if (NF < 7 || NF > 8 || !c_path($2) || !(c_hint_type in c_types) || $4 !~ /^(identified|candidate)$/ || $5 !~ /^(file|command)$/) { c_bad++; next }
        if (++c_hints > max_entries) { c_hint_omitted++; next }
        c_hroot[c_hints] = $2; c_htype[c_hints] = c_hint_type; c_hstrength[c_hints] = $4
        c_hkind[c_hints] = $5; c_hsource[c_hints] = $6; c_hlocator[c_hints] = $7; c_hhash[c_hints] = $8
    } else if ($1 == "link") {
        c_link_state = c_state_alias($8)
        if (NF < 8 || NF > 9 || !c_path($2) || $3 !~ /^(process|service|endpoint)$/ || $5 !~ /^(file|command)$/ || !c_status(c_link_state)) { c_bad++; next }
        if (++c_links > max_entries) { c_link_omitted++; next }
        c_lroot[c_links] = $2; c_lrelation[c_links] = $3; c_lvalue[c_links] = $4
        c_lkind[c_links] = $5; c_lsource[c_links] = $6; c_llocator[c_links] = $7; c_lstatus[c_links] = c_link_state; c_lhash[c_links] = $9
    } else if ($0 != "") c_bad++
}

function c_add(root, type, strength, source_path, source_kind, locator, sha,    key,id) {
    if (!c_path(root) || !(type in c_types)) return 0
    key = root SUBSEP type
    if (key in c_component) {
        id = c_component[key]
        if (strength == "identified") c_strength[id] = strength
    } else {
        if (c_count >= max_components) {
            if (!(key in c_component_dropped)) { c_component_dropped[key] = 1; c_component_omitted++ }
            return 0
        }
        id = ++c_count; c_component[key] = id; c_croot[id] = root; c_type[id] = type; c_strength[id] = strength
        c_id[id] = "filesystem:" length(host) ":" host ":" length(root) ":" root ":" type
    }
    if (source_path != "") {
        c_src_add(id, source_kind, source_path, locator, sha)
        if (c_origin[id] == "" || (strength == "identified" && c_origin_strength[id] != "identified") ||
            (strength == c_origin_strength[id] && source_path < c_origin[id])) {
            c_origin[id] = source_path; c_origin_kind[id] = source_kind; c_origin_locator[id] = locator; c_origin_hash[id] = sha
            c_origin_strength[id] = strength
        }
    }
    return id
}

function c_source(kind, path, locator, sha,    line) {
    line = ""
    if (kind == "file" && locator ~ /;line=[0-9]+$/) { line = locator; sub(/^.*;line=/, "", line) }
    return "{" (kind == "command" ? "\"command\":[" c_q(path) "]" : "\"file\":" c_q(path)) ",\"locator\":" c_q(locator) ",\"sha256\":" c_hash(sha) (line != "" ? ",\"line\":" (line + 0) : "") ",\"collected_utc\":" (collected_at == "" ? "null" : c_q(collected_at)) "}"
}

function c_item(id, field, json, identity,    key,itemkey) {
    key = id SUBSEP field; itemkey = key SUBSEP identity
    if (itemkey in c_seen) return
    c_seen[itemkey] = 1; c_total[key]++
    if (c_kept[key] >= max_items || length(c_json[key]) + length(json) + 1 > max_array_bytes) { c_omitted[key]++; return }
    c_json[key] = c_json[key] (c_kept[key] ? "," : "") json; c_kept[key]++
}

function c_src_add(id, kind, path, locator, sha) { c_item(id, "sources", c_source(kind, path, locator, sha), kind SUBSEP path SUBSEP locator SUBSEP sha) }

function c_data_server_in_scope(root,    key,parts) {
    # Overlapping views retain all selected roots even though c_scan keeps the
    # most specific one. A later additional data/ view must not split a server.
    for (key in c_scopes) {
        split(key, parts, SUBSEP)
        if (c_inside(root, parts[2])) return 1
    }
    return 0
}

function c_data_server_root(i,    dir,parent,root) {
    dir = c_parent(c_epath[i]); parent = tolower(c_base(dir)); root = dir
    # Keep each configured cluster distinct, including arbitrarily named
    # instances. Do not promote a root beyond its selected scan boundary.
    if (parent ~ /^(data|conf|config|bin)$/ && c_data_server_in_scope(c_parent(dir))) root = c_parent(dir)
    return root
}

function c_data_server_type(root,    j,p,b) {
    if (tolower(c_base(root)) == "webinfrastructureplatformdataserver") return "web_database"
    # WIP has an established report identity. A PostgreSQL config alongside its
    # launcher must not create a second generic component at the same root.
    for (j = 1; j <= c_entries; j++) {
        p = c_epath[j]; b = tolower(c_base(p))
        if (c_ekind[j] == "file" && c_usable(j) && c_lifecycle[j] == "runtime" &&
            b ~ /^webinfdsvrc(_shared|_usermods)?[.]sh$/ && c_data_server_root(j) == root) return "web_database"
    }
    return "postgresql_data_server"
}

function c_signature(i,    p,b,dir,parent,typ,strong,root) {
    if (!c_usable(i) || c_lifecycle[i] != "runtime") return
    p = c_epath[i]; b = tolower(c_base(p)); dir = c_parent(p); parent = tolower(c_base(dir))
    if (c_ekind[i] == "directory") {
        if (b in c_named) c_add(p, c_named[b], "candidate", p, "file", "directory-name candidate; configuration and service not validated", "")
        if (b ~ /^lev[0-9]+$/) c_add(p, "configuration_level", "candidate", p, "file", "level directory-name candidate", "")
        if (parent == "webappserver") c_add(p, "web_app_server", "candidate", p, "file", "instance directory under WebAppServer; arbitrary instance name", "")
        if (b == "9.4" && parent == "sasfoundation") c_add(p, "sas_foundation", "candidate", p, "file", "Foundation directory candidate", "")
        return
    }
    if (c_ekind[i] != "file") return
    root = dir; typ = ""; strong = "identified"
    if (b == "omaconfig.xml" || b ~ /^metadataserver(_usermods)?\.sh$/) typ = "metadata_server"
    else if (b ~ /^pooledworkspaceserver(_usermods)?\.sh$/) typ = "pooled_workspace_server"
    else if (b ~ /^workspaceserver(_usermods)?\.sh$/) typ = "workspace_server"
    else if (b ~ /^storedprocessserver(_usermods)?\.sh$/) typ = "stored_process_server"
    else if (b ~ /^((sas)?batchserver|sasbatch)(_usermods)?\.sh$/) typ = "batch_server"
    else if (b ~ /^objectspawner(_usermods)?\.sh$/) typ = "object_spawner"
    else if (b ~ /^connectspawner(_usermods)?\.sh$/) typ = "connect_spawner"
    else if (b ~ /^connectserver(_usermods)?\.sh$/) typ = "connect_server"
    else if (b ~ /^olapserver(_usermods)?\.sh$/) typ = "olap_server"
    else if (b ~ /^gridserver(_usermods)?\.sh$/) typ = "sas_grid_server"
    else if (b ~ /^schedulingserver(_usermods)?\.sh$/) typ = "scheduling_server"
    else if (b == "deploymenttesterserver.sh") typ = "deployment_tester"
    else if (b == "remoteservices.sh") typ = "remote_services"
    else if (b == "irstudio.sh") typ = "information_retrieval_studio"
    else if (b ~ /^webinfdsvrc(_shared|_usermods)?[.]sh$/) { typ = "web_database"; root = c_data_server_root(i) }
    else if (b ~ /^(aacmndbsvrc|dcmcomdsvrc)(_shared|_usermods)?[.]sh$/) { root = c_data_server_root(i); typ = c_data_server_type(root) }
    else if (b ~ /^postgresql([.]auto|[.]usermods)?[.]conf$/) { root = c_data_server_root(i); typ = c_data_server_type(root) }
    else if (b ~ /^pg_(hba|ident)[.]conf$/) { root = c_data_server_root(i); typ = c_data_server_type(root); strong = "candidate" }
    else if (b == "sas.servers" || b == "level_env.sh") typ = "configuration_level"
    else if (b == "js.conf") typ = "process_manager"
    else if (b == "lsf.conf" || b == "lsf.shared" || b ~ /^lsf\.cluster\./) typ = "lsf_cluster"
    else if (b == "server.xml" && parent == "conf") { typ = "web_app_server"; root = c_parent(dir); strong = "candidate" }
    else if (b == "server.xml") { typ = "web_app_server"; strong = "candidate" }
    else if (b == "catalina.sh" && parent == "bin") { typ = "web_app_server"; root = c_parent(dir) }
    else if (b == "httpd.conf") { typ = "web_server"; root = parent == "conf" ? c_parent(dir) : dir }
    else if (b == "sas" && parent == "9.4" && tolower(c_base(c_parent(dir))) == "sasfoundation") typ = "sas_foundation"
    if (typ != "") c_add(root, typ, strong, p, "file", "recognized component marker: " c_base(p) "; file presence, not execution or operational acceptance", c_ehash[i])
    # Directory conventions are candidates even when the caller supplied only
    # file records. A custom instance with a distinctive launcher works too.
    if (parent in c_named) c_add(dir, c_named[parent], "candidate", p, "file", "component-directory candidate: " c_base(dir), c_ehash[i])
}

function c_depth_owner(path, containers,    j,best,len) {
    best = 0; len = -1
    for (j = 1; j <= c_count; j++) {
        if (containers == 1 && !c_container(c_type[j])) continue
        if (containers == 0 && c_container(c_type[j])) continue
        if (containers == 2 && (c_container(c_type[j]) || c_type[j] == "unknown")) continue
        if (c_inside(path, c_croot[j]) && length(c_croot[j]) > len) { best = j; len = length(c_croot[j]) }
    }
    return best
}

function c_unknown(i,    path,root,owner,tail,pos,anchor) {
    path = c_epath[i]; owner = c_depth_owner(path, 1)
    root = owner ? c_croot[owner] : c_scan[i]
    if (path == root) return owner ? owner : c_add(root, "unknown", "unknown", path, "file", "unclassified selected root; inventory only", "")
    tail = substr(path, length(root) + (root == "/" ? 1 : 2)); pos = index(tail, "/")
    if (pos) anchor = root "/" substr(tail, 1, pos - 1)
    else if (c_ekind[i] == "directory") anchor = path
    else if (owner) return owner
    else anchor = root
    if (root == "/") sub(/^\/\//, "/", anchor)
    return c_add(anchor, "unknown", "unknown", path, "file", "unrecognized component boundary; inventory only unless an existing safe parser explicitly recognizes a file", c_ehash[i])
}

function c_sensitive_inventory(path,    b) {
    b = tolower(c_base(path))
    return b ~ /^credentials[^\/]*[.]properties$/ || b ~ /^(gfsecurity[.]properties|tomcat-users[.]xml|metaparms[.]sas)$/ ||
           (tolower(path) ~ /\/activemq\/conf\// && b ~ /^(users|groups)[.]properties$/)
}

function c_fallback(i, id,    b,typ) {
    if (c_lifecycle[i] != "runtime") return "inventory"
    b = tolower(c_base(c_epath[i]))
    # Legacy observations must not re-enable operational-log parsing. These
    # paths are excluded by current discovery and the main collection guard.
    if (b ~ /[.](log|out)($|[.])/ || b ~ /_log($|[.])/ || c_parser[i] == "log" || c_parser[i] == "certificate") return "inventory"
    # A generic additional/properties root cannot override the broker credential
    # store policy. These files are inventoried without opening their contents.
    if (c_sensitive_inventory(c_epath[i])) return "inventory"
    # Known environment files retain their meaning in custom contexts/paths.
    # Only literal permitted assignments are parsed: never execute scripts, and
    # never send an arbitrary .sh file through a generic properties parser.
    if (c_ekind[i] == "file" && c_usable(i)) {
        if (b ~ /^sas[.]servers([.](pre|mid))?$/) return "startup"
        if (b ~ /^(metadataserver|objectspawner|schedulingserver|deploymenttesterserver|remoteservices|irstudio|webinfdsvrc|tcruntime-ctl|hq-agent|hq-server|geode-locator)[.]sh$/) return "service_control"
        if (b == "olapserver.sh" && c_epath[i] ~ /\/[^\/]+\/OLAPServer\/OLAPServer[.]sh$/) return "service_control"
        if (b == "connectspawner_usermods.sh" && c_epath[i] ~ /\/ConnectSpawner\/ConnectSpawner_usermods[.]sh$/) return "shell_env"
        if (b == "startup.prerequisites" && c_epath[i] ~ /\/Web\/WebAppServer\/[^\/]+\/conf\/startup[.]prerequisites$/) return "properties"
        if (b == "lsf_daemons" && c_epath[i] ~ /\/(etc|bin|sbin|init[.]d)\/lsf_daemons$/) return "service_control"
        if (b == "connectspawner.sh" && c_epath[i] ~ /\/ConnectSpawner\/ConnectSpawner[.]sh$/) return "service_control"
        if (b == "dipjobrunner.sh" && c_epath[i] ~ /\/Web\/Applications\/SASWIPSchedulingServices[^\/]*\/dip\/DIPJobRunner[.]sh$/) return "service_control"
        if ((b == "activemq" && c_epath[i] ~ /\/Web\/activemq\/bin\/activemq$/) ||
            (b == "httpdctl" && c_epath[i] ~ /\/Web\/WebServer\/bin\/httpdctl$/)) return "service_control"
        if (b ~ /^(webinfdsvrc|aacmndbsvrc|dcmcomdsvrc)(_shared|_usermods)?[.]sh$/) return "service_control"
        if (b ~ /^sasenv(_local|_usermods)?([.]sh)?$/ || b ~ /^level_env(_usermods)?[.]sh$/ || b == "setenv.sh" ||
            b ~ /^(metadataserver|workspaceserver|pooledworkspaceserver|storedprocessserver|batchserver|objectspawner|gridserver|sasbatch)(_usermods)?[.]sh$/) return "shell_env"
        if (b == "install.properties") return "properties"
        if (b == "wrapper.conf") return "java_wrapper"
    }
    # An operator's generic additional/*.conf catalog view must not override
    # the exact recognized configuration syntax of an identified component.
    # Keep its rule/root provenance; specialized explicit parser selections win.
    if (c_parser[i] == "cfg" && c_rule[i] == "additional_conf") {
        if (b == "httpd.conf" && c_type[id] == "web_server") return "httpd"
        if (c_type[id] == "web_database" || c_type[id] == "postgresql_data_server") {
            if (b ~ /^postgresql([.]auto|[.]usermods)?[.]conf$/) return "postgresql"
            if (b == "pg_hba.conf") return "pg_hba"
            if (b == "pg_ident.conf") return "pg_ident"
        }
    }
    if (c_parser[i] != "") return c_parser[i]
    if (c_ekind[i] != "file" || !c_usable(i)) return "inventory"
    typ = c_type[id]
    if (b ~ /^sasv9[^\/]*\.cfg$/ || b ~ /^autoload(_usermods)?\.cfg$/) return "cfg"
    if (b == "httpd.conf") return "httpd"
    if (b ~ /^(omaconfig|metadataconfig|omrconfig|server|context|plan|registry)\.xml$/ || b ~ /^logconfig[^\/]*\.xml$/) return "xml"
    if (typ == "web_app_server" && tolower(c_epath[i]) ~ /\/conf\/catalina\/localhost\/[^\/]+[.]xml$/) return "xml"
    if (typ == "metadata_server" && b == "lbconfignocluster.xml") return "xml"
    if (typ == "deployment_tester" && tolower(c_epath[i]) ~ /\/config\/default[^\/]*[.]xml$/) return "xml"
    if (b == "deploymentregistry.txt") return "registry_text"
    if (b ~ /[.]response(file)?$/) return "response"
    if (b ~ /^sas94_.*[.]txt$/ || b ~ /[.]sid$/) return "sid"
    if (b == "js.conf") return "grid"
    if (b ~ /^lsf\.(conf|shared|cluster\..+)$/ || b ~ /^lsb\.(queues|hosts|params)$/) return "grid"
    if (b ~ /^(autoexec[^\/]*|appserver_autoexec(_usermods)?)\.sas$/) return "sas"
    if (b ~ /^postgresql([.]auto|[.]usermods)?[.]conf$/) return "postgresql"
    if (b == "pg_hba.conf") return "pg_hba"
    if (b == "pg_ident.conf") return "pg_ident"
    if (typ == "web_app_server" && b == "catalina.properties") return "properties"
    # Custom components retain bounded, allowlisted configuration extraction.
    # Unknown syntax is reported by the parser; files are never executed/copied raw.
    if (b ~ /[.](cfg|conf)$/) return "cfg"
    if (b ~ /[.]properties$/) return "properties"
    if (b ~ /[.]xml$/) return "xml"
    return "inventory"
}

function c_prepare(    i,j,n,parent,owner,p,root,key,len,scan,st,reason,obj,field,best,similar,role) {
    for (i = 1; i <= c_entries; i++) {
        p = c_epath[i]
        if (c_hash(c_out_hash[p]) != "null") c_ehash[i] = c_out_hash[p]
        if (c_out_bytes[p] ~ /^[0-9]+$/) c_ebytes[i] = c_out_bytes[p]
    }
    for (i = 1; i <= c_entries; i++) c_signature(i)
    for (i = 1; i <= c_hints && i <= max_entries; i++) {
        # Runtime hints require an actual command source. A directory or shared
        # lsf.conf alone cannot distinguish a Grid controller/execution node.
        if (c_htype[i] ~ /^lsf_(control|execution)$/ && c_hkind[i] != "command") { c_bad++; continue }
        c_add(c_hroot[i], c_htype[i], c_hstrength[i], c_hsource[i], c_hkind[i], c_hlocator[i], c_hhash[i])
    }
    n = c_count
    for (i = 1; i <= n; i++) if (c_type[i] ~ /^(workspace_server|pooled_workspace_server|stored_process_server|batch_server|olap_server|sas_grid_server)$/) {
        parent = c_parent(c_croot[i])
        # Derive a context only inside a discovered boundary, never / or an
        # arbitrary parent outside the selected roots.
        for (j = 1; j <= c_entries; j++) if (c_inside(c_croot[i], c_scan[j]) && parent != c_scan[j] && c_inside(parent, c_scan[j])) {
            c_add(parent, "application_context", "candidate", c_origin[i], c_origin_kind[i], "parent of configured SAS server instance; context identity not queried", c_origin_hash[i]); break
        }
    }
    for (i = 1; i <= c_entries; i++) {
        owner = c_depth_owner(c_epath[i], 2)
        if (!owner) owner = c_unknown(i)
        c_owner[i] = owner
        if (!owner) continue
        if (c_lifecycle[i] != "runtime") c_deferred[owner]++
        else c_runtime_entries[owner]++
        if (c_ekind[i] == "directory" && c_estatus[i] != "completed") c_incomplete_dirs[owner]++
        if (c_ekind[i] == "file" || c_ekind[i] == "symlink") {
            c_file_count[owner]++
            c_mode[i] = c_fallback(i, owner)
            if (c_rule[i] == "") c_rule[i] = c_mode[i] == "inventory" ? "discovery_inventory" : "discovery_basename_" c_mode[i]
            if (c_lifecycle[i] == "runtime" && c_mode[i] == "inventory" && c_type[owner] != "unknown" &&
                tolower(c_base(c_epath[i])) ~ /[.](xml|conf|cfg|properties)$/ && !c_sensitive_inventory(c_epath[i])) {
                c_unparsed_file[i] = 1; c_unparsed[owner]++
            }
            # Parser selection and authorization have different owners. A broad
            # historical file rule must not override the discovered component.
            c_roles[i] = c_types[c_type[owner]]
            p = c_epath[i]; st = p in c_out_status ? c_out_status[p] : "not_available"; reason = p in c_out_reason ? c_out_reason[p] : "collection_outcome_not_supplied"
            if (c_lifecycle[i] != "runtime") {
                if (st == "completed") st = "partial"
                reason = "lifecycle_" c_lifecycle[i] "; contents not interpreted; " reason
            } else if (c_unparsed_file[i]) {
                if (st == "completed") st = "partial"
                reason = "unparsed_configuration; no supported parser; " reason
            }
            c_out_counts[owner SUBSEP st]++
            if (reason ~ /^operator_excluded/) c_excluded[owner]++
            field = c_mode[i] == "log" || tolower(c_base(p)) ~ /\.(log|out)$/ ? "logs" : "files"
            obj = "{\"path\":" c_q(p) ",\"kind\":" c_q(c_ekind[i]) ",\"lifecycle\":" c_q(c_lifecycle[i]) ",\"parser\":" c_q(c_mode[i]) ",\"rule\":" c_q(c_rule[i]) ",\"status\":" c_q(st) ",\"reason\":" c_q(reason) ",\"bytes\":" (c_ebytes[i] ~ /^[0-9]+$/ ? c_ebytes[i] + 0 : "null") ",\"sha256\":" c_hash(c_ehash[i]) ",\"source\":" c_source("file", p, "filesystem entry; bounded collector inventory", c_ehash[i]) "}"
            c_item(owner, field, obj, p)
            c_src_add(owner, "file", p, "filesystem entry; bounded collector inventory", c_ehash[i])
        }
    }
    for (i = 1; i <= c_links && i <= max_entries; i++) {
        best = c_depth_owner(c_lroot[i], -1)
        if (!best) { c_unassociated_links++; continue }
        len = length(c_croot[best]); similar = 0
        for (j = 1; j <= c_count; j++) if (length(c_croot[j]) == len && c_inside(c_lroot[i], c_croot[j])) similar++
        for (j = 1; j <= c_count; j++) if (length(c_croot[j]) == len && c_inside(c_lroot[i], c_croot[j])) {
            field = c_lrelation[i] == "process" ? "processes" : c_lrelation[i] == "service" ? "services" : "endpoints"
            obj = "{\"value\":" c_q(c_lvalue[i]) ",\"matched_path\":" c_q(c_lroot[i]) ",\"status\":" c_q(c_lstatus[i]) ",\"association\":" jquote(similar > 1 ? "ambiguous_same_path" : "longest_path_prefix") ",\"source\":" c_source(c_lkind[i], c_lsource[i], c_llocator[i], c_lhash[i]) "}"
            c_item(j, field, obj, c_lroot[i] SUBSEP c_lvalue[i] SUBSEP c_lsource[i]); c_src_add(j, c_lkind[i], c_lsource[i], c_llocator[i], c_lhash[i])
            if (similar > 1) c_ambiguous[j]++
        }
    }
    for (i = 1; i <= c_count; i++) {
        c_order[i] = i
        # Stable component order without non-POSIX asorti().
        for (j = i; j > 1 && c_id[c_order[j]] < c_id[c_order[j-1]]; j--) { n = c_order[j]; c_order[j] = c_order[j-1]; c_order[j-1] = n }
    }
}

function c_array(id, field) { return "[" c_json[id SUBSEP field] "]" }
function c_count_object(id, array,    n,k,fields,s,sep) {
    n = split("files logs processes services endpoints sources", fields, " "); s = "{"; sep = ""
    for (k = 1; k <= n; k++) { s = s sep jquote(fields[k]) ":" (array[id SUBSEP fields[k]] + 0); sep = "," }
    return s "}"
}

function c_export(id,    root,scan,level,context,installation,configuration,i,j,status,lim,omitted,partial,counts,value,total,main_source,main_hash,saved_kind,eligible) {
    root = c_croot[id]; scan = ""; level = ""; context = ""
    for (i = 1; i <= c_entries; i++) if (c_inside(root, c_scan[i]) && length(c_scan[i]) > length(scan)) scan = c_scan[i]
    for (i = 1; i <= c_count; i++) if (c_inside(root, c_croot[i])) {
        if (c_type[i] == "configuration_level" && length(c_croot[i]) > length(level)) level = c_croot[i]
        if (c_type[i] == "application_context" && length(c_croot[i]) > length(context)) context = c_croot[i]
    }
    installation = configuration = ""
    if (c_local == "local") for (i in c_scopes) {
        split(i, c_scope_parts, SUBSEP)
        if (c_inside(root, c_scope_parts[2])) {
            if (c_scope_parts[1] == "sas_home" && length(c_scope_parts[2]) > length(installation)) installation = c_scope_parts[2]
            if (c_scope_parts[1] == "config" && length(c_scope_parts[2]) > length(configuration)) configuration = c_scope_parts[2]
        }
    }
    if (configuration != "" && level != "" && c_inside(level, configuration)) configuration = level
    status = "not_available"
    total = c_file_count[id] + 0
    if (total && c_out_counts[id SUBSEP "completed"] == total) status = "completed"
    else if (c_out_counts[id SUBSEP "completed"] || c_out_counts[id SUBSEP "partial"] || c_excluded[id]) status = "partial"
    else if (c_out_counts[id SUBSEP "failed"]) status = "failed"
    omitted = 0
    for (i in c_omitted) { split(i, c_parts, SUBSEP); if (c_parts[1] == id) omitted += c_omitted[i] }
    lim = "\"Discovery describes recorded components; it does not validate service health or prove runtime context.\""
    if (c_strength[id] == "candidate") lim = lim ",\"Candidate identification from path structure; requires configuration or runtime confirmation.\""
    if (c_type[id] == "unknown") lim = lim ",\"Unrecognized component; files are inventoried and never executed.\""
    if (c_type[id] == "lsf_cluster") lim = lim ",\"Shared LSF configuration does not identify the controller or execution role.\""
    if (c_local == "undetermined") lim = lim ",\"No source-host ownership inferred from offline packaging.\""
    if (c_strength[id] != "identified" && status == "completed") {
        status = "partial"
        lim = lim ",\"Inventory is collected, but component identification remains unconfirmed.\""
    }
    if (omitted) { lim = lim ",\"Array size or item limit: omitted_counts records every omitted association.\""; if (status == "completed") status = "partial" }
    if (c_ambiguous[id]) { lim = lim ",\"Multiple component types share the matched path; associations are ambiguous.\""; if (status == "completed") status = "partial" }
    if (c_excluded[id]) lim = lim ",\"Operator excluded collection of one or more associated files.\""
    if (c_deferred[id]) {
        lim = lim ",\"Lifecycle policy preserved reference, historical or payload entries without interpreting their contents; deferred entries: " c_deferred[id] ".\""
        if (status == "completed" || status == "not_available") status = "partial"
    }
    if (c_incomplete_dirs[id]) {
        lim = lim ",\"One or more component directories were inaccessible, deferred or limited; their contents are not fully inventoried.\""
        if (status == "completed" || status == "not_available") status = "partial"
    }
    if (c_unparsed[id]) {
        lim = lim ",\"Known component has technical configuration files without a supported parser; inventory does not constitute completed configuration collection.\""
        if (status == "completed") status = "partial"
    }
    if (c_bad || c_entry_omitted || c_component_omitted || c_hint_omitted || c_link_omitted) { lim = lim ",\"Input validation or discovery limits affected this inventory; see discovery summary.\""; if (status == "completed") status = "partial" }
    eligible = scan != "" && c_local == "local" && !(c_deferred[id] && !c_runtime_entries[id])
    value = "{\"id\":" c_q(c_id[id]) ",\"name\":" c_q(c_base(root)) ",\"type\":" c_q(c_type[id]) ",\"role\":" c_q(c_types[c_type[id]]) ",\"host\":" (host == "" ? "null" : c_q(host)) ",\"evidence_kind\":" jquote(c_origin_kind[id] == "command" && !total ? "runtime" : "filesystem") ",\"locality\":" c_q(c_local) ",\"scan_root_eligible\":" (eligible ? "true" : "false") ",\"paths\":{\"root\":" c_q(root) ",\"scan_root\":" (scan == "" ? "null" : c_q(scan)) ",\"installation\":" (installation == "" ? "null" : c_q(installation)) ",\"configuration\":" (configuration == "" ? "null" : c_q(configuration)) ",\"level\":" (level == "" ? "null" : c_q(level)) ",\"context\":" (context == "" ? "null" : c_q(context)) "},\"files\":" c_array(id, "files") ",\"logs\":" c_array(id, "logs") ",\"processes\":" c_array(id, "processes") ",\"services\":" c_array(id, "services") ",\"endpoints\":" c_array(id, "endpoints") ",\"sources\":" c_array(id, "sources") ",\"identification_status\":" c_q(c_strength[id]) ",\"collection_status\":" c_q(status) ",\"file_count\":" total ",\"counts\":" c_count_object(id, c_total) ",\"omitted_counts\":" c_count_object(id, c_omitted) ",\"limitations\":[" lim "]}"
    if (length(value) > max_record_bytes) {
        # Preserve identity, state and exact omitted totals, rather than silently
        # dropping an oversized component. Full file inventory remains separate.
        for (i = 1; i <= 6; i++) { split("files logs processes services endpoints sources", c_fields, " "); c_omitted[id SUBSEP c_fields[i]] = c_total[id SUBSEP c_fields[i]] }
        value = "{\"id\":" c_q(c_id[id]) ",\"name\":" c_q(c_base(root)) ",\"type\":" c_q(c_type[id]) ",\"host\":" (host == "" ? "null" : c_q(host)) ",\"evidence_kind\":\"filesystem\",\"locality\":" c_q(c_local) ",\"scan_root_eligible\":false,\"paths\":{\"root\":" c_q(root) "},\"files\":[],\"logs\":[],\"processes\":[],\"services\":[],\"endpoints\":[],\"sources\":[],\"identification_status\":" c_q(c_strength[id]) ",\"collection_status\":\"partial\",\"file_count\":" total ",\"counts\":" c_count_object(id, c_total) ",\"omitted_counts\":" c_count_object(id, c_omitted) ",\"limitations\":[\"Component record byte limit; associations remain in separate bounded inventories.\"]}"
    }
    source = c_origin[id] != "" ? c_origin[id] : root; source_sha = c_origin_hash[id]
    saved_kind = ENVIRON["S94_SOURCE_KIND"]; ENVIRON["S94_SOURCE_KIND"] = c_origin_kind[id]
    emit("sas.components", value, c_strength[id] == "identified" ? "confirmed" : "inferred", "component_discovery", c_origin_locator[id], 0)
    ENVIRON["S94_SOURCE_KIND"] = saved_kind
}

END {
    if (s94_helper_failed) exit 2
    if (mode !~ /^(plan|preview|export)$/) exit 2
    c_prepare()
    if (mode == "plan") {
        for (c_i = 1; c_i <= c_entries; c_i++) if (c_ekind[c_i] == "file" || c_ekind[c_i] == "symlink") {
            c_j = c_owner[c_i]
            print c_epath[c_i], c_mode[c_i] != "" ? c_mode[c_i] : "inventory", c_lifecycle[c_i] != "runtime" ? "lifecycle_" c_lifecycle[c_i] : c_unparsed_file[c_i] ? "unparsed_configuration" : c_rule[c_i] != "" ? c_rule[c_i] : "discovery_inventory", c_roles[c_i] != "" ? c_roles[c_i] : "custom", c_j ? c_id[c_j] : "unclassified:" c_scan[c_i], c_j ? c_type[c_j] : "unknown", c_j ? c_croot[c_j] : c_scan[c_i]
        }
    } else if (mode == "preview") {
        for (c_i = 1; c_i <= c_count; c_i++) { c_j = c_order[c_i]; print c_id[c_j], c_type[c_j], c_types[c_type[c_j]], c_croot[c_j], c_strength[c_j], c_file_count[c_j] + 0 }
    } else {
        for (c_i = 1; c_i <= c_count; c_i++) c_export(c_order[c_i])
        source = s94_initial_source != "" ? s94_initial_source : "component discovery observations"; source_sha = ""
        emit("sas.discovery.summary", "{\"components\":" c_count + 0 ",\"entries\":" c_entries + 0 ",\"invalid_records\":" c_bad + 0 ",\"entries_omitted\":" c_entry_omitted + 0 ",\"components_omitted\":" c_component_omitted + 0 ",\"hints_omitted\":" c_hint_omitted + 0 ",\"links_omitted\":" c_link_omitted + 0 ",\"unassociated_links\":" c_unassociated_links + 0 ",\"health_validation\":\"not_performed\"}", (c_bad || c_entry_omitted || c_component_omitted || c_hint_omitted || c_link_omitted) ? "inferred" : "confirmed", "collection_execution", "component discovery bounded observation inventory", 0)
    }
}
