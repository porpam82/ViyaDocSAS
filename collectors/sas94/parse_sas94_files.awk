# POSIX awk projections of bounded, read-only SAS configuration evidence.
# Load sas94_json.awk first. Input is one already-bounded named file or stdin.
# Modes: cfg, properties, response, xml, registry_text, sid, sas, log, pam, grid,
# httpd, postgresql, pg_hba, pg_ident, limits, nsswitch, shell_env, java_wrapper.
# suggestions emits only validated Metadata TSV suggestions for the wizard.
# XML is an attribute-oriented subset, validated before any facts are emitted.
# It never loads DTDs, entities, schemas, includes, programs or referenced paths.

BEGIN {
    f_limit = 20000
    f_occurrence_limit = 1000
    for (f_i = 0; f_i < 256; f_i++) f_ord[sprintf("%c", f_i)] = f_i
    if (!length(s94_nul) && (ARGC==1 || (ARGC==2 && ARGV[1]=="-"))) {
        # Protect stdin before BusyBox's ordinary reader can split NUL records.
        # NUL-free lines retain exactly the same final-newline convention as the
        # ordinary input rule. A transformed forbidden byte is never evidence.
        f_byte_command=s94_original_byte_command("")
        while((f_byte_read=(f_byte_command | getline f_byte_line))>0)
            f_text=f_text f_byte_line "\n"
        f_byte_close=close(f_byte_command)
        if(f_byte_read!=0 || f_byte_close!=0)f_error="original_input_byte_guard_failed"
        exit
    }
}

FNR==1 {
    if(!s94_original_bytes_safe(FILENAME))f_error="unsafe_original_input_bytes_or_read_failure"
}

{
    f_text = f_text $0 "\n"
}

END {
    f_original_text = f_text
    if (substr(f_text, 1, 3) == sprintf("%c%c%c", 239, 187, 191))
        f_text = substr(f_text, 4)
    f_install_properties = mode == "properties" && tolower(source) ~ /(^|\/)install[.]properties$/
    if (!f_utf8(f_text)) f_error = "unsupported_text_encoding_or_control_bytes"
    if (mode == "properties_classification") {
        f_nonxml_reference_classification()
        exit
    }
    if (mode == "xml_classification") {
        f_reference_location = f_xml_reference_location()
        if (!f_error) f_xml(1)
        f_xml_reference_result()
        exit
    }
    if (!f_error) {
        if (mode == "order_summary") f_order_summary()
        else if (mode == "wizard_paths") f_wizard_paths()
        else if (mode == "xml" || mode == "registry_xml_history" || mode == "commercial") {
            f_xml(1)
            if (!f_error) f_xml(0)
        } else if (mode == "sid") f_sid()
        else if (mode == "registry_text" || mode == "registry_history") f_registry_text()
        else if (mode == "log") f_logs()
        else if (mode == "sas") f_sas()
        else if (mode == "pam") f_pam()
        else if (mode == "httpd") f_httpd()
        else if (mode == "postgresql") f_postgresql()
        else if (mode == "pg_hba") f_pg_hba()
        else if (mode == "pg_ident") f_pg_ident()
        else if (mode == "limits") f_limits()
        else if (mode == "nsswitch") f_nsswitch()
        else if (mode == "grid") f_grid()
        else if (mode == "shell_env") { f_shell_environment(); f_library_startup(); f_service_source_effects() }
        else if (mode == "library_presence") f_library_presence()
        else if (mode == "service_source_presence") f_service_source_presence()
        else if (mode == "service_control") { f_shell_environment(); f_service_control(); f_service_delegate() }
        else if (mode == "service_delegate") f_service_delegate()
        else if (mode == "startup") { f_startup(); f_service_readiness() }
        else if (mode == "java_wrapper") f_java_wrapper()
        else if (mode == "deployment_backup") f_configuration()
        else if (mode == "properties" && f_service_selector_path(source)) f_service_bundle_selector()
        else if (mode == "cfg" || mode == "properties" || mode == "response" || mode == "suggestions") f_configuration()
        else f_error = "unsupported_parser_mode"
    }
    if (mode == "cfg" && tolower(source) ~ /\/sasv9_usermods[.]cfg$/) f_configuration_text()
    # Scope the observation to literal settings in this exact bounded file.
    # Includes, process arguments and inherited JVM defaults remain independent.
    if (!f_error && (mode == "java_wrapper" || mode == "shell_env") && f_heap_seen) {
        size = ENVIRON["S94_SOURCE_BYTES"]
        if (size ~ /^[0-9]+$/ && (size+0 == length(f_original_text) || size+0 == length(f_original_text)-1)) {
            explicit_minimum = 0
            count = split(f_text, heap_lines, "\n")
            for (i=1; i<=count; i++)
                if (heap_lines[i] !~ /^[[:space:]]*#/ && heap_lines[i] ~ /-Xms|wrapper[.]java[.]initmemory|-XX:InitialHeapSize/)
                    explicit_minimum = 1
            if (!explicit_minimum)
                f_emit("sas.jvm.xms_absence", jquote("no_explicit_xms_in_file"), "file_configuration", "Complete file: no explicit initial heap setting", 1)
        }
    }
    if (resource_index) exit
    f_state = f_error ? "not_available" : f_partial ? "partial" : f_records ? "completed" : "not_available"
    f_reason = f_error ? f_error : f_partial ? "unsupported_or_limited_items_recorded" : f_records ? "selected_fields_only" : "no_supported_fields"
    if (mode == "suggestions") {
        if (suggestion_status == "yes") {
            f_suggestion_bad = f_error || f_partial
            for (f_suggestion_key in f_suggestion_conflicts) f_suggestion_bad = 1
            print "_status\t" (f_suggestion_bad ? "ambiguous" : "ok")
        }
        if (!f_error && !f_partial) {
            split("metaserver metaport metarepository", f_suggestion_keys, " ")
            for (f_i = 1; f_i <= 3; f_i++) {
                f_suggestion_key = f_suggestion_keys[f_i]
                if ((f_suggestion_key in f_suggestions) && !(f_suggestion_key in f_suggestion_conflicts)) print f_suggestion_key "\t" f_suggestions[f_suggestion_key]
            }
        }
    } else {
        f_endpoint_summary = ENVIRON["S94_COMPONENT_OBSERVATIONS"] != "" ? ",\"endpoint_links_written\":" (f_endpoint_written + 0) ",\"endpoint_links_omitted\":" (f_endpoint_omitted + 0) : ""
        emit("collection.file_parse", "{\"mode\":" jquote(mode) ",\"records\":" (f_records + 0) ",\"omitted\":" (f_omitted + 0) ",\"status\":" jquote(f_state) ",\"reason\":" jquote(f_reason) f_endpoint_summary "}", f_error || !f_records ? "not_found" : f_partial ? "inferred" : "confirmed", "collection_execution", "parser:" mode, 1)
    }
}

# An explicitly bounded usermods snapshot preserves quotes, comments and
# whitespace. Normalized settings remain separate. Never export a partly
# scrubbed file as complete, and never read a referenced key or execute code.
function f_configuration_text(    size,original,lower) {
    size=ENVIRON["S94_SOURCE_BYTES"]; original=f_original_text
    if (size ~ /^[0-9]+$/ && size+0==length(original)-1) original=substr(original,1,length(original)-1)
    lower=tolower(original)
    if (size !~ /^[0-9]+$/ || size+0!=length(original) || f_error || f_partial || f_omitted || !f_records ||
        !safe(original) || lower ~ /password|passwd|metapass|secret|token|credential|private.?key|authorization.?code|installation.?key|access.?key/) {
        f_partial = 1
        f_emit("sas.configuration.unresolved", "{\"reason\":\"complete_usermods_text_unavailable_or_excluded\",\"expression_exported\":false}",
               "collection_execution", "Complete usermods text not exported; selected settings remain available", 1, "inferred")
        return
    }
    f_emit("sas.configuration.source_text", "{\"value\":" jquote(original) ",\"complete\":true,\"bytes\":" (size+0) ",\"encoding\":\"utf-8\"}",
           "literal_source_not_executed", "Complete bounded usermods file text; no normalization", 1)
}

function f_trim(s) { sub(/^[[:space:]]+/, "", s); sub(/[[:space:]]+$/, "", s); return s }
function f_clear(a,    k) { for (k in a) delete a[k] }
function f_count_newlines(s,    x) { x = s; return gsub(/\n/, "", x) }
function f_q(s) { if (!safe(s)) { f_omitted++; return "null" }; return jquote(s) }
function f_pair(k, v) { return jquote(k) ":" f_q(v) }
function f_emit(key, value, class, locator, line, state,    saved) {
    if (resource_index) return
    if ((mode == "registry_history" && key ~ /^sas[.]/) ||
        (mode == "registry_xml_history" && key ~ /^sas[.](products|hotfixes|maintenance)$/)) {
        sub(/^sas[.]/, "sas.registry_history.", key)
        locator = "historical_or_all_versions; not current installation assertion; " locator
    }
    if (f_records >= f_limit) { f_partial = 1; return }
    saved = host
    if (class == "planned_configuration" || class == "supplied_license" || class == "software_order") host = ""
    emit(key, value, state == "" ? "confirmed" : state, class, locator, line)
    host = saved
    f_records++
}

function f_utf8(s,    i,n,b,c,need,min,max,j) {
    n = length(s)
    for (i = 1; i <= n; i++) {
        b = f_ord[substr(s, i, 1)]
        if (b < 128) { if (b < 32 && b != 9 && b != 10 && b != 13) return 0; continue }
        if (b >= 194 && b <= 223) { need = 1; min = 128; max = 191 }
        else if (b >= 224 && b <= 239) { need = 2; min = b == 224 ? 160 : 128; max = b == 237 ? 159 : 191 }
        else if (b >= 240 && b <= 244) { need = 3; min = b == 240 ? 144 : 128; max = b == 244 ? 143 : 191 }
        else return 0
        if (i + need > n) return 0
        for (j = 1; j <= need; j++) {
            c = f_ord[substr(s, i + j, 1)]
            if (c < (j == 1 ? min : 128) || c > (j == 1 ? max : 191)) return 0
        }
        i += need
    }
    return 1
}

function f_codepoint(n) {
    if (n < 32 || n == 127 || n > 1114111 || (n >= 55296 && n <= 57343)) { f_decode_error = 1; return "" }
    if (n < 128) return sprintf("%c", n)
    if (n < 2048) return sprintf("%c%c", 192 + int(n / 64), 128 + n % 64)
    if (n < 65536) return sprintf("%c%c%c", 224 + int(n / 4096), 128 + int(n / 64) % 64, 128 + n % 64)
    return sprintf("%c%c%c%c", 240 + int(n / 262144), 128 + int(n / 4096) % 64, 128 + int(n / 64) % 64, 128 + n % 64)
}

function f_hex(s,    n,i,c,p) {
    n = 0; s = tolower(s)
    for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1); p = index("0123456789abcdef", c)
        if (!p) { f_decode_error = 1; return 0 }
        n = n * 16 + p - 1
    }
    return n
}

function f_entities(s,    out,i,j,t,n) {
    out = ""
    for (i = 1; i <= length(s); i++) {
        if (substr(s, i, 1) != "&") { out = out substr(s, i, 1); continue }
        j = index(substr(s, i), ";")
        if (!j || j > 16) { f_decode_error = 1; return "" }
        t = substr(s, i + 1, j - 2)
        if (t == "amp") out = out "&"
        else if (t == "lt") out = out "<"
        else if (t == "gt") out = out ">"
        else if (t == "quot") out = out "\""
        else if (t == "apos") out = out "'"
        else if (t ~ /^#[0-9]+$/) out = out f_codepoint(substr(t, 2) + 0)
        else if (t ~ /^#x[0-9a-fA-F]+$/) out = out f_codepoint(f_hex(substr(t, 3)))
        else { f_decode_error = 1; return "" }
        i += j - 1
    }
    return out
}

function f_allowed(k,    l) {
    l = tolower(k)
    if (l ~ /password|passwd|metapass|(^|[._-])(pwd|pass)($|[._-])|secret|token|credential|private.?key|authorization.?code|installation.?key|access.?key/) return 0
    if (l ~ /^webappsrv[.]([a-z0-9_-]+[.])?is_enabled$/ ||
        l ~ /^webapp[.][a-z0-9_.-]+[.]contextroot$/ ||
        l ~ /^webappsrv[.]server[a-z0-9_-]*[.]name$/ ||
        l ~ /^webappsrv[.][a-z0-9_-]+[.]server$/) return 1
    if (l ~ /^(log|logdir|errorlog|customlog|wrapper.logfile|config|autoexec|logconfigloc|sasroot|sashome|work|utilloc|memsize|sortsize|sumsize|cpucount|threads|encoding|locale|metaserver|metaport|metarepository|sslcalistloc|sslcertloc|sslprotocols|sslprotocol|sslcertificatefile|sslcacertificatefile|servername|listen|iomport|port|hostname|host|repositorydir|journaldir)$/) return 1
    if (k ~ /^(SAS_HOME|SAS_INSTALLATION_DATA|CUSTOMIZED_PLAN_PATH|MACHINE_SELECTION|SELECTED_PRODUCTS|CONFIGURATION_DIRECTORY|CONFIGURATION_LEVEL)$/) return 1
    if (k ~ /^(JS_SERVER|JS_PORT|JS_TOP|JS_ENVDIR|JS_BINDIR|JS_SERVERDIR|JS_CONFDIR|JS_DATADIR|JS_LOGDIR|JS_ADMINS)$/) return 1
    if (k ~ /^(LSF_CLUSTER_NAME|LSF_SERVER_HOSTS|LSF_LIM_PORT|LSF_RES_PORT|LSB_MBD_PORT|LSB_SBD_PORT|LSF_CONFDIR|LSF_SERVERDIR|LSF_BINDIR|LSB_SHAREDIR|LSF_ENVDIR|LSF_TOP)$/) return 1
    if (l ~ /^(default_realm|dns_lookup_kdc|dns_lookup_realm|kdc|admin_server|domains|services|id_provider|auth_provider|access_provider|ldap_uri|krb5_realm|krb5_server|ldap_search_base)$/) return 1
    if (tolower(source) ~ /\/sasauth[.]conf$/ && l ~ /^(methods|pamservice|pam_service|maxtries|maxtriesperiod|maxtrieswait)$/) return 1
    if (l ~ /^(netencryptalgorithm|sslpvtkeyloc|objectserverparms)$/) return 1
    if (source == "/etc/openldap/ldap.conf" && l ~ /^(uri|base|tls_cacert|tls_cacertdir|tls_reqcert)$/) return 1
    if (tolower(source) ~ /\/gemfire[.]properties$/ && l ~ /^(locators|start-locator|mcast-port|mcast-address|bind-address|server-bind-address|log-level|log-file|statistic-archive-file|enable-cluster-configuration|use-cluster-configuration)$/) return 1
    return l ~ /(^|[._-])(dir|directory|path|location|file|filename|logfile|port|hostname|protocol|retention|schedule)($|[._-])|(service|group|server|component)\.name$|(^|\.)host\.name$|^os\.localhost\.|(authentication|dataserver)\.type$|\.service\.dependencies$|(^|\.)truststore$|(^|\.)keystore$/
}

function f_setting(k, v, locator, line,    obj,l) {
    if (mode == "deployment_backup") {
        if (tolower(source) !~ /\/backup\/backupserver[.]ini$/ ||
            k !~ /^backupserver[.](vault[.]dir|workspace[.]dir|tier[.]name|host[.]alias)$/) return
        if (!safe(v) || !safe(k) || v == "" || v ~ /[[:cntrl:]$`@]|(^|\/)\.\.($|\/)/ ||
            (k ~ /[.]dir$/ && v !~ /^\//) ||
            (k ~ /[.](name|alias)$/ && v !~ /^[A-Za-z0-9_.-]+$/)) { f_partial=1; f_omitted++; return }
        obj="{\"record_type\":\"local_configuration\",\"property\":" jquote(k) ",\"value\":" jquote(v) ",\"runtime_tested\":false}"
        f_emit("sas.deployment_backup", obj, "file_configuration", locator, line)
        return
    }
    if (resource_index) {
        if (k ~ /^(plan[.]dir|plan[.]file|sas[.]startup[.]location|LastSSDDir|LastSidFile|SAS_SOFTWARE_DEPOT|SOFTWARE_DEPOT|CUSTOMIZED_PLAN_PATH)$/ && f_literal(v))
            print k "\t" v
        return
    }
    if (mode == "suggestions" && tolower(k) ~ /^(metaserver|metaport|metarepository)$/ && !safe(v))
        f_suggestion_conflicts[tolower(k)] = 1
    # Restrict prerequisite extracts to literal named endpoints.
    if (source ~ /\/startup[.]prerequisites$/ &&
        (tolower(k) !~ /^(webserver|cachelocator|sharedservices|jms|decisionmanagerds|modelmanagerds|dmservices)$/ ||
         v !~ /^[A-Za-z0-9_.-]+:[0-9]+$/ || int(substr(v,index(v,":")+1)) < 1 || int(substr(v,index(v,":")+1)) > 65535)) { f_omitted++; return }
    if ((source !~ /\/startup[.]prerequisites$/ && !f_allowed(k)) || !safe(v) || !safe(k) || (f_install_properties && !f_literal(v))) {
        f_omitted++
        if (f_install_properties) f_partial = 1
        return
    }
    l = tolower(k)
    # Record only a path to a key, never open/copy the key. Restrict the
    # compound server option to recognized technical parameters.
    if (l == "sslpvtkeyloc" && (v !~ /^\// || v ~ /[;$`|<>]/)) { f_omitted++; f_partial = 1; return }
    if (l == "objectserverparms" && !f_object_parameters(v)) { f_omitted++; f_partial = 1; return }
    # These Deployment Wizard fields describe a configuration snapshot, not
    # installed products or running instances. Preserve false as well as true.
    if (l ~ /^webapp[.][a-z0-9_.-]+[.]contextroot$/ && v !~ /^\/?[A-Za-z0-9_.\/-]+$/) {
        f_omitted++; f_partial = 1; return
    }
    if (l ~ /^webappsrv[.]([a-z0-9_-]+[.])?is_enabled$/ && tolower(v) !~ /^(true|false|yes|no|1|0)$/) {
        f_omitted++; f_partial = 1; return
    }
    if (l ~ /^webappsrv[.][a-z0-9_-]+[.]server$/ && v !~ /^[A-Za-z_][A-Za-z0-9_.-]*$/) {
        f_omitted++; f_partial = 1; return
    }
    if (l ~ /^webappsrv[.]server[a-z0-9_-]*[.]name$/ && (v == "" || v !~ /^[A-Za-z0-9_. -]+$/)) {
        f_omitted++; f_partial = 1; return
    }
    if (mode == "suggestions") {
        if (l !~ /^(metaserver|metaport|metarepository)$/) return
        if (v == "" || length(v) > 512 || v ~ /[[:cntrl:]]/ ||
            (l == "metaserver" && v !~ /^[A-Za-z0-9_.:-]+$/) ||
            (l == "metaport" && (v !~ /^[0-9]+$/ || v + 0 < 1 || v + 0 > 65535))) {
            f_suggestion_conflicts[l] = 1
            return
        }
        if ((l in f_suggestions) && f_suggestions[l] != v) f_suggestion_conflicts[l] = 1
        else f_suggestions[l] = v
        return
    }
    obj = "{" f_pair("key", k) "," f_pair("value", v) "}"
    f_emit("sas.configuration", obj, "file_configuration", locator, line)
    if (l ~ /^(log|logdir|errorlog|customlog|wrapper[.]logfile)$/)
        f_emit("sas.log_locations", "{" f_pair("path", v) "," f_pair("property", k) "}", "file_configuration", locator, line)
    if (k ~ /^JS_/) f_emit("sas.grid", obj, "file_configuration", locator, line)
    if (k ~ /^LSF_/) f_emit("sas.grid", obj, "file_configuration", locator, line)
    if (k ~ /^LSB_/) f_emit("sas.grid", obj, "file_configuration", locator, line)
    if (l ~ /authentication|^(default_realm|dns_lookup_kdc|dns_lookup_realm|kdc|admin_server|domains|services|id_provider|auth_provider|access_provider|ldap_uri|krb5_realm|krb5_server|ldap_search_base)$/ ||
        (tolower(source) ~ /\/sasauth[.]conf$/ && l ~ /^(methods|pamservice|pam_service)$/) || source == "/etc/openldap/ldap.conf")
        f_emit("security.authentication", obj, "file_configuration", locator, line)
    if (l ~ /ssl|tls|certificate|truststore|keystore/) f_emit("security.tls", obj, "file_configuration", locator, line)
    if (l ~ /^(sslcalistloc|sslcertloc|sslcertificatefile|sslcacertificatefile)$/) f_cert_reference(v)
    if (source == "/etc/openldap/ldap.conf" && l == "tls_cacert") f_cert_reference(v)
    if (l ~ /(^|[._-])port($|[._-])|^iomport$/) f_emit("sas.ports", obj, "recorded_configuration", locator, line)
    if (l ~ /^(metaserver|metaport|servername|listen|iomport|port|hostname|host)$/ || l ~ /(^|[._-])(port|hostname|protocol)($|[._-])|(^|\.)host\.name$/)
        f_component_endpoint("configured_parameter " k "=" v, locator, line)
    if (tolower(source) ~ /\/gemfire[.]properties$/ && l ~ /^(locators|start-locator|mcast-address|bind-address|server-bind-address)$/)
        f_component_endpoint("configured_parameter " k "=" v, locator, line)
}

function f_component_endpoint(value, locator, line,    destination,counter,loaded,fields,row,sha) {
    destination = ENVIRON["S94_COMPONENT_OBSERVATIONS"]
    if (destination == "") return
    # The collector supplies a private destination. Configuration data can never
    # choose a write path. Only literal, permitted endpoint properties reach here.
    if (!safe(value) || !safe(source) || !safe(locator) || value ~ /[[:cntrl:]]/ ||
        source !~ /^\// || source ~ /[[:cntrl:]]/ || locator ~ /[[:cntrl:]]/ || length(value) > 2048) {
        f_partial = 1; f_endpoint_omitted++; f_omitted++; return
    }
    counter = destination ".budget"
    if (!f_endpoint_initialized) {
        loaded = (getline f_endpoint_budget < counter)
        close(counter)
        if (loaded > 0) {
            if (split(f_endpoint_budget, fields, "\t") != 2 || fields[1] !~ /^[0-9]+$/ || fields[2] !~ /^[0-9]+$/) f_endpoint_budget_invalid = 1
            else { f_endpoint_total = fields[1] + 0; f_endpoint_bytes = fields[2] + 0 }
        }
        f_endpoint_initialized = 1
    }
    sha = length(source_sha) == 64 && source_sha ~ /^[0-9a-fA-F]+$/ ? source_sha : ""
    row = "link\t" source "\tendpoint\t" value "\tfile\t" source "\t" locator ";line=" line "\tconfirmed\t" sha
    if (f_endpoint_budget_invalid || f_endpoint_total >= 2000 || f_endpoint_bytes + length(row) + 1 > 2097152) {
        f_partial = 1; f_endpoint_omitted++; f_omitted++; return
    }
    print row >> destination
    close(destination)
    f_endpoint_total++; f_endpoint_bytes += length(row) + 1; f_endpoint_written++
    print f_endpoint_total "\t" f_endpoint_bytes > counter
    close(counter)
}

function f_cert_reference(v,    destination,lower) {
    destination = ENVIRON["S94_CERT_REFERENCES"]
    if (destination == "" || !safe(v) || substr(v, 1, 1) != "/" || substr(v, 2, 1) == "/" || length(v) < 2 || v ~ /[[:cntrl:]&$%`]|(^|\/)\.\.?($|\/)/ || v ~ /\/$/) return
    lower = tolower(v)
    if (lower ~ /\.(key|p12|pfx|jks|kdb|stash)$/ || (v in f_cert_seen)) return
    print v >> destination
    close(destination)
    f_cert_seen[v] = 1
}

function f_unquote(s,    q) {
    s = f_trim(s); q = substr(s, 1, 1)
    if ((q == "'" || q == "\"") && substr(s, length(s), 1) == q) return substr(s, 2, length(s) - 2)
    return s
}

function f_decode_property(s,    out,i,c,t,n) {
    if (s ~ /^[A-Za-z]:\\/ || substr(s, 1, 2) == "\\\\") return s
    out = ""
    for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1)
        if (c != "\\") { out = out c; continue }
        i++; t = substr(s, i, 1)
        if (t == "u") {
            if (length(s) - i < 4 || substr(s, i + 1, 4) !~ /^[0-9a-fA-F]+$/) { f_decode_error = 1; return "" }
            n = f_hex(substr(s, i + 1, 4)); out = out f_codepoint(n); i += 4
        } else if (t == "n") out = out "\n"
        else if (t == "r") out = out "\r"
        else if (t == "t") out = out "\t"
        else if (t == "f") { f_decode_error = 1; return "" }
        else if (t == "") { f_decode_error = 1; return "" }
        else out = out t
    }
    return out
}

function f_strip_comments(s, is_sas,    out,i,c,p,q,block,stmt,start) {
    out = ""; start = 1
    for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1); p = substr(s, i, 2)
        if (block) {
            if (p == "*/") { out = out "  "; block = 0; i++ }
            else out = (out) (c == "\n" ? "\n" : " ")
        } else if (stmt) {
            out = (out) (c == "\n" ? "\n" : " ")
            if (c == ";") { stmt = 0; start = 1 }
        } else if (q != "") {
            out = out c
            if (c == q) {
                if (substr(s, i + 1, 1) == q) { out = out q; i++ }
                else q = ""
            }
        } else if (p == "/*") { out = out "  "; block = 1; i++ }
        else if (is_sas && (p == "%*" || (start && c == "*"))) { stmt = 1; out = out " " }
        else {
            out = out c
            if (c == "'" || c == "\"") q = c
            if (c == ";") start = 1
            else if (c !~ /[[:space:]]/) start = 0
        }
    }
    if (block || q != "" || stmt) { f_partial = 1; f_comment_incomplete = 1 }
    return out
}

function f_configuration(    text,n,i,s,p,first,slashes,j,c,esc,k,v,rest,q,token) {
    # sasauth.conf uses # line comments, which may contain unmatched quotes.
    text = (mode == "cfg" || mode == "suggestions") && tolower(source) !~ /\/sasauth[.]conf$/ ? f_strip_comments(f_text, 0) : f_text
    if (f_comment_incomplete) return
    n = split(text, f_lines, "\n"); p = ""
    if (f_lines[n] == "") n--
    for (i = 1; i <= n; i++) {
        s = f_lines[i]
        if (p == "") first = i
        else sub(/^[[:space:]]+/, "", s)
        p = p s
        slashes = 0
        for (j = length(p); j > 0 && substr(p, j, 1) == "\\"; j--) slashes++
        if (mode != "cfg" && mode != "suggestions" && slashes % 2 && p !~ /[=:][[:space:]]*[A-Za-z]:\\/) { p = substr(p, 1, length(p) - 1); continue }
        s = f_trim(p); p = ""
        if (s == "" || s ~ /^[#!;]/) continue
        if (mode == "cfg" || mode == "suggestions") sub(/^-/, "", s)
        esc = 0; rest = ""
        for (j = 1; j <= length(s); j++) {
            c = substr(s, j, 1)
            if (esc) esc = 0
            else if (c == "\\") esc = 1
            else if (c ~ /[[:space:]=:]/) { rest = substr(s, j); break }
        }
        if (rest == "") { f_omitted++; if (f_install_properties) f_partial = 1; continue }
        k = substr(s, 1, j - 1); v = f_trim(rest); sub(/^[=:][[:space:]]*/, "", v)
        f_decode_error = 0
        if (mode != "cfg" && mode != "suggestions") { k = f_decode_property(k); v = f_decode_property(v) }
        else {
            q = substr(v, 1, 1)
            if (q == "'" || q == "\"") {
                token = ""
                for (j = 2; j <= length(v) && substr(v, j, 1) != q; j++) token = token substr(v, j, 1)
                if (j > length(v)) { f_partial = 1; continue }
                v = token
            } else {
                sub(/[[:space:]]+#.*$/, "", v)
                if (tolower(k) ~ /^(log|logdir|errorlog|customlog|wrapper.logfile|config|autoexec|logconfigloc|sasroot|work|utilloc|memsize|sortsize|sumsize|cpucount|encoding|locale|metaserver|metaport|metarepository)$/) sub(/[[:space:]].*$/, "", v)
            }
        }
        if (f_decode_error) { f_partial = 1; continue }
        f_setting(k, f_unquote(v), "property:" k, first)
    }
    if (p != "") f_partial = 1
}

# A static, deliberately small Shell subset. No statements are sourced,
# expanded, run, or interpreted as effective process configuration.
function f_object_parameters(v,    a,n,i,p,k,t) {
    n = split(v,a,/[[:space:]]+/)
    for (i=1;i<=n;i++) {
        p=index(a[i],"="); if (!p) return 0
        k=tolower(substr(a[i],1,p-1)); t=substr(a[i],p+1)
        if (k !~ /^(cel|protocol|port|classfactory|trustsaspeer|hostknownby)$/ || t == "" || t ~ /[;$`|<>]/) return 0
        if (t ~ /^'/ && t ~ /'$/) t=substr(t,2,length(t)-2)
        if (t !~ /^[A-Za-z0-9_.\/:,-]+$/) return 0
    }
    return n>0
}

function f_shell_kind(k) {
    if (mode == "service_control") {
        if (k == "PGDATA") return "path"
        if (k == "PGPORT") return "port"
    }
    if (tolower(source) ~ /\/objectspawner_usermods[.]sh$/) {
        if (k == "USERMODS") return "spawner_options"
        if (k ~ /^(CERT_HOME|CERT_LOC|CERT_KEY|CALIST_LOC)$/) return "path"
    }
    if (k ~ /^(JAVA_OPTS|JAVA_OPTIONS|JVM_OPTS|JVM_OPTIONS|CATALINA_OPTS|SAS_JAVA_OPTIONS|JAVA_TOOL_OPTIONS|_JAVA_OPTIONS)$/) return "jvm"
    if (k ~ /^(SASROOT|SASHOME|SAS_HOME|SASCONFIG|SAS_CONFIG|SAS_CONFIG_ROOT|SASV9_CONFIG|SASUSER|SAS_WORK|WORK|UTILLOC|SAS_UTIL|SAS_LOG_CONFIG|JAVA_HOME|JRE_HOME|CATALINA_HOME|CATALINA_BASE|CATALINA_TMPDIR|TMPDIR|TKPATH|PATH|LD_LIBRARY_PATH|LIBPATH|SHLIB_PATH|OPENSSL_PATH|TKESSL_OPENSSL_LIB|TKERSA2_OPENSSL_LIB|TKECERT_CRYPTO_LIB|ODBCHOME|ODBCINI|ORACLE_HOME)$/) return "path"
    if (k ~ /^(LANG|LC_ALL|SAS_ENCODING|SAS_LOCALE)$/) return "name"
    return ""
}

function f_shell_omit(k, reason, line,    obj) {
    f_partial = 1; f_omitted++
    obj = "{\"reason\":" jquote(reason) ",\"expression_exported\":false"
    if (k != "" && f_shell_kind(k) != "") obj = obj ",\"key\":" jquote(k)
    f_emit("sas.configuration.unresolved", obj "}", "literal_source_not_executed", mode == "java_wrapper" ? "static Java wrapper limitation" : "static Shell limitation", line, "inferred")
}

function f_shell_continues(s,    i,c,q,esc) {
    q = ""; esc = 0; f_shell_open_quote = ""
    for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1)
        if (esc) { esc = 0; continue }
        if (q == "" && c == "#" && (i == 1 || substr(s, i - 1, 1) ~ /[[:space:]]/)) return 0
        if (q != "'" && c == "\\") { esc = 1; continue }
        if (q != "") { if (c == q) q = "" }
        else if (c == "'" || c == "\"") q = c
    }
    f_shell_open_quote = q
    return esc && q != "'"
}

function f_shell_rhs(s,    i,c,q,nextc,done,started) {
    f_shell_value = ""; f_shell_dynamic = 0
    f_shell_literal_source=s
    q = ""; done = started = 0
    for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1); nextc = substr(s, i + 1, 1)
        if (q == "'") {
            if (c == "'") q = ""
            else f_shell_value = f_shell_value c
            continue
        }
        if (q == "\"" && c == "\"") { q = ""; continue }
        if (q == "" && c ~ /[[:space:]]/) { done = 1; continue }
        if (q == "" && c == "#" && (done || !started)) {f_shell_literal_source=f_trim(substr(s,1,i-1));break}
        if (done) return 0
        if (c == "\\" && q != "'") {
            if (nextc == "") return 0
            if (q == "" || nextc ~ /[$"\\]/) { f_shell_value = f_shell_value nextc; i++; started = 1; continue }
            f_shell_value = f_shell_value c; continue
        }
        if (q == "" && (c == "'" || c == "\"")) { q = c; started = 1; continue }
        if (c == "`" || (c == "$" && nextc == "(")) return 0
        if (q == "" && c ~ /[;&|<>()*?!{}]/) return 0
        if (c == "$") f_shell_dynamic = 1
        f_shell_value = f_shell_value c; started = 1
    }
    return q == ""
}

# Split static option text without expanding Shell syntax. Parameter expansions
# and embedded quotes remain opaque tokens, so a fallback such as ${X:- -Xmx9g}
# or a quoted unknown property cannot manufacture independent literal flags.
function f_shell_option_tokens(value, tokens,    i,c,nextc,q,depth,esc,t,n) {
    f_clear(tokens); q = ""; depth = esc = n = 0; t = ""
    if (value ~ /`|\$\(/) return -1
    for (i = 1; i <= length(value); i++) {
        c = substr(value, i, 1); nextc = substr(value, i + 1, 1)
        if (esc) { t = t c; esc = 0; continue }
        if (c == "\\") { t = t c; esc = 1; continue }
        if (c == "$" && nextc == "{") { t = t "${"; depth++; i++; continue }
        if (depth) {
            # Quoting inside a parameter expansion needs full Shell grammar.
            # Leave the assignment unresolved rather than misread a quoted }.
            if (c == "'" || c == "\"") return -1
            t = t c
            if (c == "{") depth++
            else if (c == "}") depth--
            continue
        }
        if (q != "") { t = t c; if (c == q) q = ""; continue }
        if (c == "'" || c == "\"") { t = t c; q = c; continue }
        if (c ~ /[[:space:]]/) {
            if (t != "") tokens[++n] = t
            t = ""; continue
        }
        t = t c
    }
    if (q != "" || depth || esc) return -1
    if (t != "") tokens[++n] = t
    return n
}

function f_shell_jvm(k, value, line,    n,i,t,opt,v,p,ok,obj) {
    # Never resolve variables. An unrelated variable must not hide independent
    # heap/log flags, while variable-bearing tokens cannot become literal facts.
    n = f_shell_option_tokens(value, f_shell_tokens)
    if (n < 0) { f_shell_omit(k, "unsupported_option_expression_not_interpreted", line); return }
    if (value ~ /\$/) f_shell_omit(k, "variable_reference_not_expanded", line)
    for (i = 1; i <= n; i++) {
        t = f_shell_tokens[i]; if (t == "") continue
        if (t ~ /\$/) continue
        opt = v = ""; ok = 0
        if (t ~ /^-X(ms|mx|ss)[0-9]+[kKmMgGtT]?$/) { opt = substr(t, 1, 4); v = substr(t, 5); ok = 1 }
        else if (t ~ /^-XX:(PermSize|MaxPermSize|MetaspaceSize|MaxMetaspaceSize|ReservedCodeCacheSize|MaxDirectMemorySize)=[0-9]+[kKmMgGtT]?$/ ||
                 t ~ /^-XX:(ParallelGCThreads|ConcGCThreads|ActiveProcessorCount|MaxTenuringThreshold)=[0-9]+$/) {
            p = index(t, "="); opt = substr(t, 1, p - 1); v = substr(t, p + 1); ok = 1
        } else if (t ~ /^-XX:[+-](UseG1GC|UseParallelGC|UseConcMarkSweepGC|UseNUMA)$/) { opt = "-XX:" substr(t, 6); v = substr(t, 5, 1) == "+" ? "true" : "false"; ok = 1 }
        else if (t ~ /^-D[^=]+=/) {
            p = index(t, "="); opt = substr(t, 1, p - 1); v = substr(t, p + 1)
            if (opt == "-Dconfig.lev.web.appserver.logs.dir")
                ok = v ~ /^\// && v !~ /[;"'&|<>`$@]/ && v !~ /(^|\/)\.\.(\/|$)/
            else if (opt == "-Dcom.sas.log.config.url")
                ok = v ~ /^file:\/+[^\/]/ && v !~ /^file:\/\/[^\/]/ && v !~ /[;"'&|<>`$@?#]/ && v !~ /(^|\/)\.\.(\/|$)/
            else if (opt ~ /^-D(java[.]io[.]tmpdir|java[.]library[.]path|catalina[.]home|catalina[.]base|sas[.]home|sas[.]config|javax[.]net[.]ssl[.]trustStore|javax[.]net[.]ssl[.]keyStore)$/)
                ok = v ~ /^[\/.]/ && v !~ /[;"'&|<>`$]/
            else if (opt ~ /^-D(file[.]encoding|user[.]language|user[.]country|user[.]timezone|https[.]protocols|jdk[.]tls[.]client[.]protocols|javax[.]net[.]ssl[.]trustStoreType|javax[.]net[.]ssl[.]keyStoreType)$/)
                ok = v ~ /^[A-Za-z0-9_.,\/:+-]+$/
            else if (opt ~ /^-D(java[.]awt[.]headless|java[.]net[.]preferIPv4Stack|java[.]net[.]preferIPv6Addresses)$/)
                ok = v ~ /^(true|false)$/
        }
        if (!ok || !safe(v)) { f_shell_omit(k, "unsupported_or_sensitive_JVM_option_omitted", line); continue }
        obj = "{\"variable\":" jquote(k) ",\"option\":" jquote(opt) ",\"value\":" jquote(v) ",\"scope\":\"literal_source_not_executed\",\"effective_state_verified\":false}"
        if (opt == "-Xmx" || opt == "-Xms") f_heap_seen=1
        f_emit("sas.jvm.options", obj, "literal_source_not_executed", "Shell assignment:" k ";selected JVM option:" opt, line)
        if (opt == "-Dconfig.lev.web.appserver.logs.dir" || opt == "-Dcom.sas.log.config.url")
            f_emit("sas.configuration", "{" f_pair("key", substr(opt, 3)) "," f_pair("value", v) "}", "literal_source_not_executed", "Shell assignment:" k ";selected JVM option:" opt, line)
    }
}

function f_shell_spawner(k, value, line,    n,i,t,opt,v,ok,obj,expression) {
    n = f_shell_option_tokens(value, f_shell_tokens)
    if (n < 0) { f_shell_omit(k, "unsupported_option_expression_not_interpreted", line); return }
    if (value ~ /\$/) f_shell_omit(k, "variable_reference_not_expanded", line)
    for (i = 1; i <= n; i++) {
        t = f_shell_tokens[i]
        if (t ~ /^\$/) continue
        opt = tolower(t)
        if (opt !~ /^-(sslcertloc|sslcalistloc|sslpvtkeyloc|netencryptalgorithm)$/ || i == n) {
            f_shell_omit(k, "unsupported_or_sensitive_spawner_option_omitted", line); continue
        }
        v = f_unquote(f_shell_tokens[++i]); expression = v ~ /\$/; ok = 0
        if (opt == "-netencryptalgorithm") ok = v ~ /^(SSL|TLS|AES|AES256|SAS|RC2|RC4|DES|TRIPLEDES)$/
        else if (expression) ok = v ~ /^\$/ && f_path_expression(v)
        else ok = v ~ /^\// && v !~ /[;"'&|<>`$@]/ && v !~ /(^|\/)\.\.(\/|$)/
        if (!ok || !safe(v)) { f_shell_omit(k, "unsupported_or_sensitive_spawner_option_omitted", line); continue }
        obj = "{\"key\":" jquote(substr(opt, 2)) ",\"value\":" jquote(v) ",\"scope\":\"literal_source_not_executed\",\"effective_state_verified\":false"
        if (expression) obj = obj ",\"expression\":true"
        f_emit(expression ? "sas.configuration.expressions" : "sas.configuration", obj "}",
               "literal_source_not_executed", "Shell assignment:" k ";selected spawner option:" opt, line)
    }
}

function f_shell_environment(    n,i,s,k,rhs,kind,start,continued,suffix,value,obj,cont,quoted,multiline) {
    # A here-document may contain text that looks like assignments. Do not
    # invent environment settings from its body or attempt a Shell grammar.
    if (index(f_text, "<<")) { f_shell_omit("", "here_document_syntax_not_interpreted", 1); return }
    n = split(f_text, f_lines, "\n")
    if (f_lines[n] == "") n--
    for (i = 1; i <= n; i++) {
        s = f_lines[i]; sub(/^[[:space:]]+/, "", s); start = i
        if (s == "" || s ~ /^#/) continue
        continued = multiline = 0
        cont = f_shell_continues(s); quoted = f_shell_open_quote
        while ((cont || quoted != "") && i < n && continued++ < 64 && length(s) <= 16384) {
            if (cont) s = substr(s, 1, length(s) - 1) f_lines[++i]
            else { s = s "\n" f_lines[++i]; multiline = 1 }
            cont = f_shell_continues(s); quoted = f_shell_open_quote
        }
        if (continued > 64 || length(s) > 16384 || cont || quoted != "") { f_shell_omit("", "statement_or_continuation_limit_or_unclosed_quote", start); return }
        if (multiline) { f_shell_omit("", "multiline_quoted_statement_not_interpreted", start); continue }
        if (s ~ /^export[[:space:]]+[A-Za-z_][A-Za-z0-9_]*[[:space:]]*$/) continue
        sub(/^(export|readonly)[[:space:]]+/, "", s)
        if (s !~ /^[A-Za-z_][A-Za-z0-9_]*=/) { f_shell_omit("", "unsupported_shell_statement_not_executed", start); continue }
        k = s; sub(/=.*/, "", k); kind = f_shell_kind(k)
        if (kind == "") { f_shell_omit("", "unrecognized_or_sensitive_variable_omitted", start); continue }
        rhs = substr(s, length(k) + 2)
        suffix = ";[[:space:]]*export[[:space:]]+" k "[[:space:]]*$"
        sub(suffix, "", rhs)
        if (!f_shell_rhs(rhs)) { f_shell_omit(k, "unsupported_expression_or_statement_not_executed", start); continue }
        value = f_shell_value
        if (kind == "path" && !f_service_source_safe(value)) {
            f_shell_omit(k, "sensitive_path_expression_not_exported", start);continue
        }
        if (kind == "jvm") { f_shell_jvm(k, value, start); continue }
        if (kind == "spawner_options") { f_shell_spawner(k, value, start); continue }
        if (kind == "path" && f_shell_dynamic && f_path_expression(value)) {
            # Preserve an allowlisted expression literally; never expand it or
            # publish it as a resolved path. Repeated assignments keep line order.
            obj = "{\"key\":" jquote(k) ",\"value\":" jquote(value) ",\"expression\":true,\"effective_state_verified\":false}"
            f_emit("sas.configuration.expressions", obj, "literal_source_not_executed", "Shell path expression; not expanded:" k, start)
            continue
        }
        if (f_shell_dynamic || !safe(value) || value ~ /[`$]/) { f_shell_omit(k, "dynamic_or_sensitive_value_not_exported", start); continue }
        if ((kind == "path" && (value !~ /^[\/.]/ || value ~ /[;&|<>]/)) ||
            (kind == "port" && (value !~ /^[0-9]+$/ || value + 0 < 1 || value + 0 > 65535)) ||
            (kind == "name" && value !~ /^[A-Za-z0-9_.,@:+-]+$/)) {
            f_shell_omit(k, "value_outside_technical_literal_subset", start); continue
        }
        obj = "{\"key\":" jquote(k) ",\"value\":" jquote(value) ",\"scope\":\"literal_source_not_executed\",\"effective_state_verified\":false}"
        f_emit("sas.configuration", obj, "literal_source_not_executed", "Shell assignment:" k, start)
        if (kind == "port") f_emit("sas.ports", obj, "literal_source_not_executed", "Shell assignment:" k, start)
    }
}

# A bounded source projection for library startup directories. This accepts
# selected assignments, source edges and cd statements; no command is run.
# Completeness is independent of the broader environment parser. An unfamiliar
# statement prevents the application from resolving a library through this file.
function f_library_expression(s,    q) {
    s=f_trim(s)
    if (!f_service_source_safe(s)) return ""
    # LAUNCHER_DIR is a projection token for the exact dirname idiom below,
    # never an assumed value for a similarly named user environment variable.
    if (s ~ /\$\{?LAUNCHER_DIR/) return ""
    f_lib_quoted=0;q=substr(s,1,1)
    if (q=="\"" || q=="'") {
        if (substr(s,length(s),1)!=q) return ""
        s=substr(s,2,length(s)-2);f_lib_quoted=1
        if (index(s,q) || s ~ /\\/) return ""
        # Single-quoted variables/backticks are literal, not expandable paths.
        if (q=="'" && s ~ /[$`]/) return ""
    } else if (s ~ /[[:space:]'"\\]/ && s !~ /^`dirname \$0`\/[A-Za-z0-9_.\/-]+$/) return ""
    if (q!="'" && s ~ /^`dirname \$0`\//) s="$LAUNCHER_DIR/" substr(s,14)
    if (f_startup_expression(s)) return s
    if (!f_lib_quoted || !safe(s) || s !~ /^\/[A-Za-z0-9_.\/ +:-]+$/) return ""
    return s
}
function f_library_statement(kind,key,value,line,extra) {
    f_emit("sas.library_startup", "{\"kind\":" jquote(kind) ",\"name\":" jquote(key) ",\"statement_line\":" (line+0) ",\"expression\":" jquote(value) extra "}",
           "literal_source_not_executed", "Library startup projection:" kind, line)
}
function f_library_presence(    extra,present) {
    if (source !~ /\/WorkspaceServer\/WorkspaceServer[.]sh$/) return
    extra=""
    present=ENVIRON["S94_LIBRARY_CONTEXT_LEVEL_PRESENT"]
    if (present ~ /^(true|false)$/) extra=extra ",\"context_level_file_present\":" present
    present=ENVIRON["S94_LIBRARY_HADOOP_PRESENT"]
    if (present ~ /^(true|false)$/) extra=extra ",\"level_hadoop_file_present\":" present
    if (extra!="") f_library_statement("presence","","",1,extra)
}
function f_library_startup(    base,n,i,s,k,rhs,v,a,b,test,ok,kind,j,tail,line,extra,present,aq,bq,tq,size) {
    base=source; sub(/^.*\//,"",base)
    if (base !~ /^(WorkspaceServer|appservercontext_env|level_env|hadoop_env)([_]usermods)?[.]sh$/) return
    n=split(f_text,f_lib_lines,"\n"); j=0
    for (i=1;i<=n;i++) {
        s=f_trim(f_lib_lines[i]); if (s=="" || s ~ /^#/) continue
        f_lib_code[++j]=s; f_lib_line[j]=i
    }
    n=j;ok=1
    size=ENVIRON["S94_SOURCE_BYTES"]
    if (size !~ /^[0-9]+$/ || (size+0!=length(f_original_text) && size+0!=length(f_original_text)-1)) ok=0
    for (i=1;i<=n;i++) {
        s=f_lib_code[i];line=f_lib_line[i]
        if (!f_service_source_safe(s) || s ~ /<<|\r/) {ok=0;continue}
        # SAS's literal argument-quoting tail has no directory or environment
        # side effect before exec. Match the entire ordered tail, not keywords.
        if (base=="WorkspaceServer.sh" && s=="Quoteme() {") {
            tail=""
            for (j=i;j<=n;j++) {v=f_lib_code[j];gsub(/[[:space:]]+/," ",v);tail=(tail) (j==i?"":"\n") v}
            if (tail != "Quoteme() {\nif [ $# -gt 1 ]; then\nquoteme=\"\\\"$*\\\"\"\nelse\nquoteme=$1\nfi\n}\ncmd=\"$SAS_COMMAND $USERMODS_OPTIONS \"\nfor arg in \"$@\" ; do\nQuoteme $arg\ntmp=\"$quoteme\"\ncmd=\"$cmd $tmp\"\ndone\neval exec $cmd") ok=0
            break
        }
        if (s ~ /^if \[ -f .* \]; then$/) {
            test=s;sub(/^if \[ -f /,"",test);sub(/ \]; then$/,"",test)
            test=f_library_expression(test);tq=f_lib_quoted
            a=f_lib_code[i+1];sub(/^[.] /,"",a);a=f_library_expression(a);aq=f_lib_quoted
            if (test=="" || a=="" || test!=a || tq!=aq || f_lib_code[i+1] !~ /^[.] /) {ok=0;continue}
            b="";bq=0
            if (f_lib_code[i+2]=="else" && f_lib_code[i+4]=="fi") {
                b=f_lib_code[i+3];sub(/^[.] /,"",b);b=f_library_expression(b);bq=f_lib_quoted
                if (b=="" || f_lib_code[i+3] !~ /^[.] /) {ok=0;continue};i+=4
            } else if (f_lib_code[i+2]=="fi") i+=2
            else {ok=0;continue}
            f_library_statement("source_if_file","",a,line,",\"expression_quoted\":" (aq?"true":"false") ",\"else_expression\":" jquote(b) ",\"else_expression_quoted\":" (bq?"true":"false"));continue
        }
        if (s ~ /^[.] /) {
            rhs=s;sub(/^[.] /,"",rhs);v=f_library_expression(rhs)
            if (v=="") ok=0;else f_library_statement("source","",v,line,",\"expression_quoted\":" (f_lib_quoted?"true":"false"))
            continue
        }
        if (s ~ /^cd[[:space:]]+/) {
            rhs=s;sub(/^cd[[:space:]]+/,"",rhs);v=f_library_expression(rhs)
            if (v=="") ok=0;else f_library_statement("cd","",v,line,",\"expression_quoted\":" (f_lib_quoted?"true":"false"))
            continue
        }
        if (s ~ /^export [A-Za-z_][A-Za-z0-9_]*( [A-Za-z_][A-Za-z0-9_]*)*$/) continue
        if (s=="SHOSTNAME=`hostname | awk -F. '{ printf $1 }'`") continue
        if (s ~ /^(export )?[A-Za-z_][A-Za-z0-9_]*=/) {
            sub(/^export /,"",s);k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+2)
            if (k ~ /^(IFS|CDPATH|ENV|BASH_ENV|SHELLOPTS)$/) {ok=0;continue}
            if (k ~ /^(LEVEL_ROOT|APPSERVER_ROOT|CONFIGDIR)$/) {
                v=f_library_expression(rhs)
                if (v=="") {ok=0;continue}
                f_library_statement("assignment",k,v,line,"")
                continue
            }
            if (!f_shell_rhs(rhs)) {ok=0;continue}
            v=f_shell_value
            a=v;gsub(/\$\{[A-Za-z_][A-Za-z0-9_]*\}|\$[A-Za-z_][A-Za-z0-9_]*/,"",a)
            if (f_shell_dynamic && a ~ /[$}{]/) {ok=0;continue}
            continue
        }
        if (base=="WorkspaceServer.sh" && s ~ /^exec \$SAS_COMMAND( "\$@")?$/ && i==n) continue
        ok=0
    }
    extra=",\"complete\":" (ok?"true":"false") ",\"runtime_verified\":false"
    if (base=="WorkspaceServer.sh") {
        present=ENVIRON["S94_LIBRARY_CONTEXT_LEVEL_PRESENT"]
        if (present ~ /^(true|false)$/) extra=extra ",\"context_level_file_present\":" present
        present=ENVIRON["S94_LIBRARY_HADOOP_PRESENT"]
        if (present ~ /^(true|false)$/) extra=extra ",\"level_hadoop_file_present\":" present
    }
    f_library_statement("assessment","","",1,extra)
}

# A complete mutation/source projection used only to qualify controller source
# effects. Assignment values are omitted unless needed as technical paths. This
# does not execute source files or claim the resulting environment is observed.
function f_service_source_safe(s,    lower) {
    lower=tolower(s)
    # Match explicit private identifiers/markers, not a directory word or a
    # supported product name such as SASPrivateJavaRuntimeEnvironment.
    return safe(s) && lower !~ /password|passwd|metapass|secret|token|credential|private.?key|access.?key/ &&
        lower !~ /(^|[^[:alnum:]])private_/ &&
        lower !~ /\$\{?private(\}|[^[:alnum:]_]|$)/ &&
        lower !~ /(^|[[:space:]])private[[:space:]]*=/
}
function f_service_effect(kind,name,expression,line,extra) {
    # Identifiers and source/path expressions can themselves contain private
    # information. An omitted operation makes the entire effect proof incomplete;
    # dropping its name must never look like an unchanged controller state.
    if (tolower(name)=="private" || !f_service_source_safe(name) || !f_service_source_safe(expression) || !f_service_source_safe(extra)) {
        f_service_effect_omitted=1;return
    }
    f_emit("sas.service.source_effects", "{\"kind\":" jquote(kind) ",\"name\":" jquote(name) ",\"statement_line\":" (line+0) ",\"expression\":" jquote(expression) ",\"effective_state_verified\":false,\"scope\":\"literal_source_not_executed\"" extra "}",
           "literal_source_not_executed", "Service source effects:" kind, line)
}
function f_service_source_presence(    present) {
    if (source !~ /\/level_env[.]sh$/) return
    present=ENVIRON["S94_SERVICE_HADOOP_PRESENT"]
    if (present ~ /^(true|false)$/)
        f_service_effect("presence","","hadoop_env.sh",1,",\"present\":" present)
}
function f_service_source_effects(    n,i,j,s,k,rhs,v,rest,ok,size,line,a,b,test,aq,bq,tq,expr,extra) {
    n=split(f_text,f_se_lines,"\n");j=0
    for(i=1;i<=n;i++) {
        s=f_trim(f_se_lines[i]);if(s=="" || s ~ /^#/)continue
        f_se_code[++j]=s;f_se_line[j]=i
    }
    n=j;ok=1;f_service_effect_omitted=0;size=ENVIRON["S94_SOURCE_BYTES"]
    if(size !~ /^[0-9]+$/ || (size+0!=length(f_original_text) && size+0!=length(f_original_text)-1))ok=0
    for(i=1;i<=n;i++) {
        s=f_se_code[i];line=f_se_line[i]
        if(s ~ /<<|\r/ || !f_service_source_safe(s)) {ok=0;continue}
        if(s ~ /^if \[ -f .* \]; then$/) {
            test=s;sub(/^if \[ -f /,"",test);sub(/ \]; then$/,"",test)
            test=f_library_expression(test);tq=f_lib_quoted
            a=f_se_code[i+1];sub(/^[.] /,"",a);a=f_library_expression(a);aq=f_lib_quoted
            if(test=="" || a=="" || test!=a || tq!=aq || f_se_code[i+1] !~ /^[.] /) {ok=0;continue}
            b="";bq=0
            if(f_se_code[i+2]=="else" && f_se_code[i+4]=="fi") {
                b=f_se_code[i+3];sub(/^[.] /,"",b);b=f_library_expression(b);bq=f_lib_quoted
                if(b=="" || f_se_code[i+3] !~ /^[.] /) {ok=0;continue};i+=4
            } else if(f_se_code[i+2]=="fi")i+=2
            else {ok=0;continue}
            f_service_effect("source_if_file","",a,line,",\"expression_quoted\":" (aq?"true":"false") ",\"else_expression\":" jquote(b) ",\"else_expression_quoted\":" (bq?"true":"false"));continue
        }
        if(s ~ /^[.] /) {
            rhs=s;sub(/^[.] /,"",rhs);v=f_library_expression(rhs)
            if(v=="")ok=0
            else f_service_effect("source","",v,line,",\"expression_quoted\":" (f_lib_quoted?"true":"false"))
            continue
        }
        if(s ~ /^export [A-Za-z_][A-Za-z0-9_]*( [A-Za-z_][A-Za-z0-9_]*)*$/)continue
        # This generated hostname substitution executes in a subshell and only
        # assigns SHOSTNAME in its parent; its value is deliberately not copied.
        if(s=="SHOSTNAME=`hostname | awk -F. '{ printf $1 }'`") {
            f_service_effect("assignment","SHOSTNAME","",line,",\"hostname_transform\":\"kernel_hostname_first_label_v1\"");continue
        }
        if(s ~ /^(export )?[A-Za-z_][A-Za-z0-9_]*=/) {
            sub(/^export /,"",s);k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+2)
            if(k ~ /^(IFS|CDPATH|PATH|ENV|BASH_ENV|SHELLOPTS|BASHOPTS|GLOBIGNORE|FIGNORE|FUNCNEST|POSIXLY_CORRECT|BASH_COMPAT)$/) {ok=0;continue}
            if(!f_shell_rhs(rhs)) {ok=0;continue}
            rest=f_shell_value
            gsub(/\$\{[A-Za-z_][A-Za-z0-9_]*\}|\$[A-Za-z_][A-Za-z0-9_]*/,"",rest)
            if(f_shell_dynamic && rest ~ /[$}{]/) {ok=0;continue}
            expr="";extra=""
            if(k=="SERVER_PID_FILE_NAME" && !f_shell_dynamic && f_shell_value ~ /^[A-Za-z0-9_.-]+$/ && f_shell_value!="." && f_shell_value!="..")
                extra=",\"literal_filename\":" jquote(f_shell_value)
            if(k=="SERVER_PID_FILE_NAME" && f_shell_dynamic && rhs ~ /^"[^"]+"$/ &&
               f_shell_value ~ /^[A-Za-z0-9_.-]+\$(SHOSTNAME|[{]SHOSTNAME[}])[A-Za-z0-9_.-]+$/)
                extra=",\"filename_expression\":" jquote(f_shell_value)
            if(k ~ /^(LEVEL_ROOT|APPSERVER_ROOT|CONFIGDIR)$/ || f_shell_kind(k)=="path")expr=f_library_expression(rhs)
            # Secret values and source text are never part of this projection.
            f_service_effect("assignment",k,expr,line,extra);continue
        }
        ok=0
    }
    f_service_effect("assessment","","",(n>0?f_se_line[1]:1),",\"complete\":" (ok && !f_service_effect_omitted?"true":"false") ",\"runtime_verified\":false")
}

# Startup orchestration is distinct from environment assignments. Keep selected
# source statements for review, never execute/source the file. Only a simple,
# unconditional start_servers body can establish automatic membership here.
function f_startup_expression(v,    rest,name) {
    if (!safe(v) || v ~ /[`;&|<>]/ || v !~ /^[A-Za-z0-9_.\/${}:+-]+$/) return 0
    rest=v
    while (match(rest,/\$\{?[A-Za-z_][A-Za-z0-9_]*\}?/)) {
        name=substr(rest,RSTART,RLENGTH)
        if (substr(name,1,2)=="${" && substr(name,length(name),1)!="}") return 0
        rest=substr(rest,1,RSTART-1) substr(rest,RSTART+RLENGTH)
    }
    return rest !~ /[$}{]/
}

# A literal public Usage declaration is distinct from dispatch labels (which
# can include private recursive entry points). This grammar accepts one quoted
# echo/printf argument or one comment, a script token and a bounded alternative
# list. It never expands the script token or interprets any command body.
function f_service_selector_path(path) {
    return path ~ /\/SASEnvironmentManager\/agent-[-A-Za-z0-9_.]+\/conf\/rollback[.]properties$/
}

# The vendor wrapper uses an unanchored basic-regex grep, followed by awk -F=.
# Count every compatible line, including comments and near-matching keys. Only
# one exact literal assignment can establish the selected bundle component.
function f_service_bundle_selector(    n,i,s,count,line,value) {
    if(length(f_text)>65536) {
        f_partial=1
        f_emit("sas.service.delegate_assessment","{\"complete\":false,\"reason\":\"bundle_selector_source_limit\"}",
            "literal_source_not_executed","Active bundle selector source exceeds bounded projection",1,"inferred")
        return
    }
    n=split(f_text,f_delegate_lines,"\n");count=0
    for(i=1;i<=n;i++)if(f_delegate_lines[i] ~ /set.HQ_AGENT_BUNDLE/) {count++;line=i;s=f_delegate_lines[i]}
    if(count==1 && s ~ /^set[.]HQ_AGENT_BUNDLE=[A-Za-z0-9][-A-Za-z0-9_.]*$/) {
        value=substr(s,length("set.HQ_AGENT_BUNDLE=")+1)
        if(length(value)<=128 && value!="." && value!=".." && safe(value)) {
            f_emit("sas.service.bundle_selector","{\"contract\":\"hq_agent_selected_bundle_v1\",\"property\":\"set.HQ_AGENT_BUNDLE\",\"bundle\":" jquote(value) ",\"compatible_match_count\":1,\"runtime_tested\":false}",
                "literal_source_not_executed","Unique literal active bundle selector; wrapper grep match checked; not executed",line)
            return
        }
    }
    f_partial=1
    f_emit("sas.service.delegate_assessment","{\"complete\":false,\"reason\":\"missing_ambiguous_or_nonliteral_bundle_selector\"}",
        "literal_source_not_executed","Active bundle selector not established; values omitted",line?line:1,"inferred")
}

# Recognize one complete wrapper contract, never execute its dirname/symlink,
# grep/awk, chmod or forwarding commands. The cwd conclusion is conditional on
# the separate Collector path observation and an absolute configured invocation.
# Literal JAVA_HOME differs by installation and is checked but not exported.
function f_service_delegate(    n,i,s,code,expected,line,rhs) {
    if(source !~ /\/SASEnvironmentManager\/agent-[-A-Za-z0-9_.]+\/bin\/hq-agent[.]sh$/ || length(f_text)>16384)return
    n=split(f_text,f_delegate_lines,"\n");if(n>128)return
    code="";line=0
    for(i=1;i<=n;i++) {
        s=f_trim(f_delegate_lines[i]);if(s=="" || s ~ /^#/)continue
        if(s ~ /^HQ_JAVA_HOME=/) {
            rhs=substr(s,length("HQ_JAVA_HOME=")+1)
            if(!f_shell_rhs(rhs) || f_shell_dynamic || !safe(f_shell_value) ||
               f_shell_value !~ /^\/[-A-Za-z0-9_.\/:+]+$/ || f_shell_value ~ /(^|\/)\.\.(\/|$)/)return
            s="HQ_JAVA_HOME=<literal_absolute_path>"
        }
        if(s=="echo \"Bundle $AGENT_BUNDLE does not exist!\"")s=s ";"
        if(s=="if [ $1 = \"set-property\" ]")s=s ";"
        if(s ~ /^chmod[ \t]+/)gsub(/[ \t]+/," ",s)
        if(s ~ /^AGENT_BUNDLE=/)line=i
        code=code s "\n"
    }
    expected="FINDNAME=$0\nwhile [ -h $FINDNAME ] ; do FINDNAME=`ls -ld $FINDNAME | awk '{print $NF}'` ; done\nRUNDIR=`echo $FINDNAME | sed -e 's@/[^/]*$@@'`\nunset FINDNAME\nif test -d $RUNDIR; then\ncd $RUNDIR/..\nelse\ncd ..\nfi\nROLLBACK_PROPERTIES=conf/rollback.properties\nPROP_NAME=set.HQ_AGENT_BUNDLE\nHQ_JAVA_HOME=<literal_absolute_path>\nexport HQ_JAVA_HOME\nAGENT_BUNDLE=`grep $PROP_NAME $ROLLBACK_PROPERTIES | awk -F= '{print $2}'`\nif test -d \"./bundles/$AGENT_BUNDLE\"; then\nchmod -R +x ./bundles/$AGENT_BUNDLE/bin/* > /dev/null 2>&1\nchmod -R +x ./bundles/$AGENT_BUNDLE/pdk/lib/*.sl > /dev/null 2>&1\nchmod +x ./bundles/$AGENT_BUNDLE/* > /dev/null 2>&1\nif [ $1 = \"set-property\" ];\nthen\n./bundles/$AGENT_BUNDLE/bin/hq-agent-nowrapper.sh \"$@\"\nelse\n./bundles/$AGENT_BUNDLE/bin/hq-agent.sh \"$@\"\nfi\nelse\necho \"Bundle $AGENT_BUNDLE does not exist!\";\nfi\n"
    if(code!=expected || !line)return
    f_emit("sas.service.delegate","{\"contract\":\"hq_agent_selected_bundle_v1\",\"selector_relative_path\":\"../conf/rollback.properties\",\"selector_key\":\"set.HQ_AGENT_BUNDLE\",\"bundle_root_relative_path\":\"../bundles\",\"branches\":[{\"first_argument_equals\":\"set-property\",\"helper_relative_path\":\"bin/hq-agent-nowrapper.sh\"},{\"first_argument_not_equals\":\"set-property\",\"helper_relative_path\":\"bin/hq-agent.sh\"}],\"forwards_all_arguments\":true,\"working_directory\":\"wrapper_parent\",\"path_resolution_conditions\":[\"absolute_wrapper_invocation\",\"symlink_free_wrapper_and_parent_chain\",\"whitespace_free_wrapper_path\"],\"runtime_tested\":false}",
        "literal_source_not_executed","Complete selected-bundle forwarding contract; path conditions require Collector evidence; not executed",line)
}

function f_service_action(s) {
    return length(s)<=64 && s ~ /^(-|--)?[A-Za-z0-9][A-Za-z0-9_-]*$/
}
function f_service_usage(s,line,    v,script,head,tail,format,n,a,i,j,m,words,action,actions,seen) {
    if (!safe(s) || tolower(s) ~ /password|passwd|metapass|secret|token|credential|private.?key/) return
    if (s ~ /^#[[:space:]]*/) {
        sub(/^#[[:space:]]*/, "", s); v=s
    } else {
        sub(/[[:space:]]*;[[:space:]]*$/, "", s)
        if (s ~ /^echo[[:space:]]+/) sub(/^echo[[:space:]]+/, "", s)
        else if (s ~ /^printf[[:space:]]+/) {
            sub(/^printf[[:space:]]+/, "", s)
            format=substr(s,1,6)
            if (format != "'%s\\n'" && format != "\"%s\\n\"") return
            if (substr(s,7,1) !~ /[[:space:]]/) return
            s=f_trim(substr(s,7))
        } else return
        if (!f_shell_rhs(s)) return
        v=f_shell_value
    }
    if (tolower(v) !~ /^usage:[[:space:]]+/) return
    sub(/^[^:]+:[[:space:]]+/, "", v)
    script=v; sub(/[[:space:]].*$/, "", script)
    if (!(script ~ /^[A-Za-z0-9_.\/+\-]+$/ || script ~ /^\$(0|[A-Za-z_][A-Za-z0-9_]*)$/ ||
          script ~ /^\$\{(0|[A-Za-z_][A-Za-z0-9_]*)\}$/)) return
    v=f_trim(substr(v,length(script)+1))
    if (substr(v,1,3)=="{-}") v=f_trim(substr(v,4))
    head=substr(v,1,1);tail=substr(v,length(v),1)
    if (!((head=="{" && tail=="}") || (head=="[" && tail=="]") || (head=="<" && tail==">"))) return
    v=substr(v,2,length(v)-2)
    if (length(v)>2048 || v ~ /[^A-Za-z0-9_|[:space:]-]/) return
    n=split(v,a,"|"); if (n<1 || n>32) return
    actions=""
    for(i=1;i<=n;i++) {
        action=f_trim(a[i]);gsub(/[[:space:]]+/, " ", action)
        if (tolower(action) ~ /^(command|commands|option|options|argument|arguments|operand|operands)$/) return
        m=split(action,words," ");if(m<1 || m>4) return
        for(j=1;j<=m;j++) if(!f_service_action(words[j])) return
        if(action=="") return
        if(!seen[action]++)actions=(actions) (actions!=""?",":"") jquote(action)
    }
    if(actions!="")f_emit("sas.service.actions","{\"actions\":[" actions "],\"scope\":\"documented_public_usage\",\"complete\":false,\"runtime_tested\":false}",
        "literal_source_not_executed","Literal public Usage alternatives; script not executed",line)
}

# Find only closed, single-line command substitutions. Their contents are never
# interpreted. A multiline or unfamiliar substitution stops this projection;
# unlike quotes and simple here-documents, its Shell grammar is not supported.
function f_service_substitution_end(s,start,    i,c,q,esc,depth,backtick) {
    backtick=substr(s,start,1)=="`";q="";esc=0;depth=1
    for(i=start+(backtick?1:2);i<=length(s);i++) {
        c=substr(s,i,1)
        if(c=="\n")return 0
        if(esc) {esc=0;continue}
        if(c=="\\" && q!="'") {esc=1;continue}
        if(backtick) {if(c=="`")return i;continue}
        if(q!="'" && (substr(s,i,2)=="$(" || substr(s,i,2)=="${" || c=="`"))return 0
        if(q!="") {if(c==q)q="";continue}
        if(c=="'" || c=="\"") {q=c;continue}
        if(c=="`" || substr(s,i,2)=="<<" || c ~ /[#;&|]/)return 0
        # A case-pattern ')' is not a substitution terminator. Supporting its
        # grammar here would turn this lexer into a Shell parser.
        if(substr(s,i) ~ /^case[[:space:]]/ && (i==start+2 || substr(s,i-1,1) ~ /[[:space:]]/))return 0
        if(c=="(")depth++
        else if(c==")" && --depth==0)return i
        if(depth>16)return 0
    }
    return 0
}

function f_service_parameter_end(s,start,    i,c,q,esc,depth) {
    q="";esc=0;depth=1
    for(i=start+2;i<=length(s);i++) {
        c=substr(s,i,1)
        if(c=="\n")return 0
        if(esc) {esc=0;continue}
        if(c=="\\" && q!="'") {esc=1;continue}
        if(q!="'" && (substr(s,i,2)=="$(" || c=="`" || (q!="" && substr(s,i,2)=="${")))return 0
        if(q!="") {if(c==q)q="";continue}
        if(c=="'" || c=="\"") {q=c;continue}
        if(c=="`" || substr(s,i,2)=="$(")return 0
        if(substr(s,i,2)=="${") {depth++;i++}
        else if(c=="}" && --depth==0)return i
        if(depth>16)return 0
    }
    return 0
}

# Locate statement boundaries, not command semantics. Only static word
# here-document delimiters are accepted; quoted delimiters and <<- tab removal
# are supported. Multiple/dynamic delimiters and compound heredoc openers stop
# further interpretation, so apparent declarations in their bodies cannot leak.
function f_service_scan(s,    i,c,q,esc,j,k,quote,word,operator,word_started) {
    q="";esc=0;operator=word_started=0;f_service_hd="";f_service_hd_tabs=0
    for(i=1;i<=length(s);i++) {
        c=substr(s,i,1)
        if(esc) {esc=0;continue}
        if(c=="\\" && q!="'") {esc=1;word_started=1;continue}
        if(q=="'") {if(c==q)q="";continue}
        if(c=="`" || substr(s,i,2) ~ /^[$<>]\($/) {
            j=f_service_substitution_end(s,i);if(!j)return -1
            i=j;word_started=1;continue
        }
        if(substr(s,i,2)=="${") {
            j=f_service_parameter_end(s,i);if(!j)return -1
            i=j;word_started=1;continue
        }
        if(q!="") {if(c==q)q="";continue}
        if(c=="'" || c=="\"") {q=c;word_started=1;continue}
        if(c=="#" && !word_started) {
            while(i<=length(s) && substr(s,i,1)!="\n")i++
            word_started=0
            continue
        }
        if(c ~ /[[:space:]]/) {word_started=0;continue}
        if(c ~ /[;&|()]/) {operator=1;word_started=0;continue}
        if(substr(s,i,2)!="<<") {word_started=c !~ /[<>]/;continue}
        if(f_service_hd!="")return -1
        j=i+2
        if(substr(s,j,1)=="-") {f_service_hd_tabs=1;j++}
        while(substr(s,j,1) ~ /[ \t]/)j++
        quote=substr(s,j,1)
        if(quote=="'" || quote=="\"")j++
        else quote=""
        k=j
        while(substr(s,j,1) ~ /[A-Za-z0-9_]/)j++
        word=substr(s,k,j-k)
        if(length(word)>64 || word !~ /^[A-Za-z_][A-Za-z0-9_]*$/)return -1
        if(quote!="") {if(substr(s,j,1)!=quote)return -1;j++}
        if(j<=length(s) && substr(s,j,1) !~ /[ \t>]/)return -1
        f_service_hd=word;i=j-1;word_started=1
    }
    if(f_service_hd!="" && (operator || q!="" || esc || index(s,"\n")))return -1
    return q!="" || esc
}

function f_service_lex(n,    i,start,s,state,count,bytes,body,closed) {
    for(i=1;i<=n;i++) {
        start=i;s=f_service_lines[i];count=0
        state=f_service_scan(s)
        while(state==1 && i<n && ++count<=64 && length(s)<=16384) {
            # Retain the newline: an escaped newline is opaque too, and source
            # line numbers must never be reconstructed from joined text.
            s=s "\n" f_service_lines[++i];state=f_service_scan(s)
        }
        if(state!=0 || length(s)>16384) {
            f_service_skip[start]=n;f_service_skip_reason[start]="unsupported_or_unclosed_shell_boundary";return
        }
        if(f_service_hd!="") {
            bytes=0;closed=0;count=0
            while(i<n && ++count<=512 && bytes<=65536) {
                body=f_service_lines[++i];bytes+=length(body)+1
                if(f_service_hd_tabs)sub(/^\t+/,"",body)
                if(body==f_service_hd) {closed=1;break}
            }
            if(!closed || bytes>65536) {
                f_service_skip[start]=n;f_service_skip_reason[start]="unclosed_or_oversized_here_document";return
            }
            f_service_skip[start]=i;f_service_skip_reason[start]="here_document_body_not_interpreted"
        } else if(i>start) {
            f_service_skip[start]=i;f_service_skip_reason[start]="multiline_statement_not_interpreted"
        } else if(s ~ /[;)][[:space:]]*case[[:space:]]/) {
            f_service_skip[start]=i;f_service_skip_reason[start]="compound_case_statement_not_interpreted"
        }
    }
}

function f_service_echo(s) {
    if(!safe(s) || tolower(s) ~ /password|passwd|metapass|secret|token|credential|private.?key/)return 0
    sub(/[[:space:]]*;[[:space:]]*$/, "", s)
    if(s !~ /^echo[[:space:]]+/)return 0
    sub(/^echo[[:space:]]+/,"",s)
    if(substr(s,1,1)!="\"" && substr(s,1,1)!="'")return 0
    return f_shell_rhs(s)
}

# One literal multiline echo can also document a command list. It must be the
# complete quoted argument after the bounded function's Usage header. A row's
# literal action is retained; parenthesized alias shorthand is explicitly left
# unexpanded. Arbitrary multiline strings and here-document bodies stay opaque.
function f_service_multiline_help(start,end,    i,s,n,rows,row,action,suffix,seen) {
    f_service_help_actions=f_service_help_lines="";f_service_help_count=f_service_help_omitted=0
    if(end-start>32)return 0
    s=f_trim(f_service_lines[start])
    for(i=start+1;i<=end;i++)s=s "\n" f_service_lines[i]
    if(!f_service_echo(f_trim(s)) || f_shell_dynamic)return 0
    n=split(f_shell_value,rows,"\n")
    if(rows[1]!="{command} is one of:")return 0
    for(i=2;i<=n;i++) {
        row=f_trim(rows[i]);if(row=="")continue
        action=row;sub(/[[:space:]].*$/,"",action)
        suffix=f_trim(substr(row,length(action)+1))
        if(suffix!="" && suffix !~ /^\(or (\[[-A-Za-z0-9_]+\])?[-A-Za-z0-9_]+\)$/)return 0
        if(!f_service_action(action) || seen[action]++ || ++f_service_help_count>32)return 0
        if(suffix!="")f_service_help_omitted=1
        f_service_help_actions=(f_service_help_actions) (f_service_help_count>1?",":"") jquote(action)
        f_service_help_lines=(f_service_help_lines) (f_service_help_count>1?",":"") (start+i-1)
    }
    return f_service_help_count>0
}

# A help table is one complete, bounded function body: literal Usage header,
# commands label, and literal indented action/description rows. Descriptions
# are checked but not exported. Blank echo lines are allowed at its edges.
# Nothing is inferred from disconnected prose or a <command> placeholder alone.
function f_service_help(start,n,    i,s,state,script,v,action,description,actions,lines,count,bytes,header,block,seen,placeholder,omitted) {
    s=f_trim(f_service_lines[start]);block=start
    if(s !~ /^[A-Za-z_][A-Za-z0-9_]*[[:space:]]*\(\)[[:space:]]*\{?$/)return
    i=start
    if(s !~ /\{$/) {if(f_trim(f_service_lines[++i])!="{")return}
    state=0;count=bytes=0;actions=lines=""
    while(++i<=n && i-start<=64 && bytes<=16384) {
        if(i in f_service_skip) {
            if(state!=1 || placeholder!="{command}" || f_service_skip_reason[i]!="multiline_statement_not_interpreted" ||
               !f_service_multiline_help(i,f_service_skip[i]))return
            actions=f_service_help_actions;lines=f_service_help_lines;count=f_service_help_count;omitted=f_service_help_omitted
            state=4;i=f_service_skip[i];continue
        }
        s=f_trim(f_service_lines[i]);bytes+=length(s)+1
        if(s=="}") {
            if(state<3 || !count)return
            f_emit("sas.service.actions","{\"actions\":[" actions "],\"usage_line\":" header ",\"action_lines\":[" lines "],\"help_block_start_line\":" block ",\"help_block_end_line\":" i ",\"usage_alternatives_omitted\":" (omitted?"true":"false") ",\"scope\":\"documented_public_usage\",\"complete\":false,\"runtime_tested\":false}",
                "literal_source_not_executed","Literal public help table; descriptions omitted; script not executed",header)
            return
        }
        if(s=="")continue
        if(s=="echo" || s=="echo \"\"" || s=="echo ''") {
            if(state==1 || state==2)return
            if(state==3)state=4
            continue
        }
        if(!f_service_echo(s))return
        v=f_shell_value
        if(state==0) {
            if(tolower(v) !~ /^usage:[[:space:]]+/)return
            sub(/^[^:]+:[[:space:]]+/,"",v)
            script=v;sub(/[[:space:]].*$/,"",script)
            if(!(script ~ /^[A-Za-z0-9_.\/+\-]+$/ || script ~ /^\$(0|[A-Za-z_][A-Za-z0-9_]*)$/ || script ~ /^\$\{(0|[A-Za-z_][A-Za-z0-9_]*)\}$/))return
            v=f_trim(substr(v,length(script)+1))
            if(v !~ /^<(command|commands|option|options)>$/ && v!="{command}")return
            state=1;header=i;placeholder=v;continue
        }
        if(f_shell_dynamic)return
        if(state==1) {if(tolower(v)!="commands:")return;state=2;continue}
        if(state==4 || v !~ /^[ \t]+[^ \t]+([ \t][ \t]+|\t)[^ \t]/)return
        sub(/^[ \t]+/,"",v);action=v;sub(/[ \t].*$/,"",action)
        description=f_trim(substr(v,length(action)+1))
        if(!f_service_action(action) || length(description)>256 || description ~ /[$`]/ || seen[action]++ || ++count>32)return
        actions=(actions) (count>1?",":"") jquote(action);lines=(lines) (count>1?",":"") i;state=3
    }
}

# Export declared labels of literal argument-dispatch cases separately, not
# arbitrary code or a claim that every branch will succeed. Nested cases remain
# separate. A literal Usage projection does not assert runtime availability.
function f_service_control(    n,i,s,k,rhs,v,level,expression,labels,m,j,a,actions,refs,alias,sensitive) {
    f_partial=1
    n=split(f_text,f_service_lines,"\n")
    f_service_lex(n)
    for(i=1;i<=n;i++) {
        if(i in f_service_skip) {
            f_emit("sas.service.control_assessment","{\"complete\":false,\"reason\":" jquote(f_service_skip_reason[i]) "}","collection_execution","Opaque service source span not interpreted",i,"inferred")
            f_clear(f_service_alias);level=0;i=f_service_skip[i];continue
        }
        s=f_trim(f_service_lines[i]);if(s=="")continue
        f_service_help(i,n)
        f_service_usage(s,i)
        if(s ~ /^#/)continue
        sensitive=(!safe(s) || tolower(s) ~ /password|passwd|metapass|secret|token|credential|private.?key/)
        if(s ~ /^[A-Za-z_][A-Za-z0-9_]*=/) {
            k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+2)
            delete f_service_alias[k]
            if(!f_shell_rhs(rhs))f_clear(f_service_alias)
            else if(f_shell_dynamic && (f_shell_value=="$1" || f_shell_value=="${1}"))f_service_alias[k]=i
            else if(f_shell_dynamic)f_clear(f_service_alias)
            if(!sensitive && k ~ /^(SERVERUSER|RUN_AS_USER|SAS_USER)$/ && f_shell_rhs(rhs) && f_shell_value ~ /^[A-Za-z_][A-Za-z0-9_.-]*[$]?$/)
                f_emit("sas.service.account","{\"name\":" jquote(f_shell_value) ",\"variable\":" jquote(k) ",\"effective_child_identity_verified\":false}","literal_source_not_executed","Literal control account declaration; not effective process identity",i)
            continue
        }
        if(s ~ /^case[[:space:]]/) {
            level++;f_service_case[level]=0
            if(sensitive || s !~ /[[:space:]]+in[[:space:]]*$/)continue
            expression=s;sub(/^case[[:space:]]+/,"",expression);sub(/[[:space:]]+in[[:space:]]*$/,"",expression)
            if(!f_shell_rhs(expression) || !f_shell_dynamic)continue
            expression=f_shell_value;alias=expression;sub(/^\$\{?/,"",alias);sub(/\}$/, "",alias)
            if(expression=="$1" || expression=="${1}" || (expression ~ /^\$/ && alias in f_service_alias)) {
                f_service_case[level]=i;f_service_expr[level]=expression;f_service_alias_line[level]=(alias in f_service_alias?f_service_alias[alias]:0)
            }
            continue
        }
        if(s ~ /^esac([;[:space:]]|$)/) {if(level>0)level--;continue}
        # Unknown commands/controls can mutate a Shell alias. They cannot carry
        # a prior $1 assignment into a later dispatcher as proven provenance.
        f_clear(f_service_alias)
        if(sensitive)continue
        if(!level || !f_service_case[level])continue
        # Labels may share a line with their body. Discard the entire body.
        if(!match(s,/^[-A-Za-z0-9_|[:space:]]+\)/))continue
        labels=substr(s,1,RLENGTH-1);gsub(/[[:space:]]/,"",labels)
        m=split(labels,a,"|");actions=""
        for(j=1;j<=m;j++) {
            if(!f_service_action(a[j])) {actions="";break}
            actions=(actions) (j>1?",":"") jquote(a[j])
        }
        if(actions!="")f_emit("sas.service.actions","{\"actions\":[" actions "],\"dispatcher_expression\":" jquote(f_service_expr[level]) ",\"dispatcher_line\":" f_service_case[level] ",\"argument_alias_line\":" f_service_alias_line[level] ",\"scope\":\"declared_argument_case_labels\",\"complete\":false,\"runtime_tested\":false}",
            "literal_source_not_executed","Literal service argument-dispatch labels; body omitted",i)
    }
    f_emit("sas.service.control_assessment","{\"complete\":false,\"reason\":\"selected_dispatch_labels_only_no_runtime_validation\"}","collection_execution","Dynamic dispatch, aliases and delegated options may require review",1,"inferred")
}


# Recognize the generated PID/log success route without running a probe or
# collecting logs. Exact parameter-only source grammar is intentional: custom
# readiness functions remain unsupported rather than being trusted by name.
function f_service_readiness_line(s,    i,c,q,esc) {
    s=f_trim(s);q="";esc=0
    for(i=1;i<=length(s);i++) {
        c=substr(s,i,1)
        if(esc) {esc=0;continue}
        if(c=="\\" && q!="'") {esc=1;continue}
        if(q!="") {if(c==q)q="";continue}
        if(c=="\"" || c=="'") {q=c;continue}
        if(c=="#" && (i==1 || substr(s,i-1,1) ~ /[[:space:]]/))return f_trim(substr(s,1,i-1))
    }
    return s
}
function f_service_readiness(    n,i,s,k,rhs,value,name,current,depth,size,ok,extra,expected_is_server_up,expected_check_match,expected_atypical) {
    expected_is_server_up="is_server_up()\n{\nMATCH=\nfor st in $RETRY_SERIES\ndo\nsleep $st\nif [ -f \"$SERVER_PID_FILE\" ];\nthen\n{\nMATCH=yes\nbreak;\n}\nfi\ndone\nif [ -z \"$MATCH\" ];\nthen\n{\nreturn 0;\n}\nfi\nSERVER_PID=`cat \"$SERVER_PID_FILE\"`\nCHKLOG=\"`echo $SLOGNAME $SCRIPT_TIME $SHOSTNAME $SERVER_PID | awk '{ printf \"%s_%s-%s-%s_%s_%s.log\", $1, substr($2,1,4),substr($2,5,2),substr($2,7,2), $3, $4 }'`\"\nif [ \"$SCONTEXT\" != \"NULL\" ];\nthen\nCHKLOG=\"${SCONTEXT}_${CHKLOG}\"\nfi\nMATCH=\nfor st in $RETRY_SERIES\ndo\nsleep $st\n$GREP \"$SERVER_UP\" \"$LOGDIR/$CHKLOG\" > /dev/null 2>&1\nif [ \"$?\" -eq 0 ];\nthen\n{\nMATCH=`$GREP \"$SERVER_UP\" \"$LOGDIR/$CHKLOG\" | awk '{ printf \"%s\\n\", $0 }' | ${TAIL}1`;\ncheck_match;\nif [ \"$?\" -eq 1 ];\nthen return 1;\nfi\n}\nfi\ndone\nnew_day_match;\nif [ \"$?\" -eq 1 ];\nthen return 1;\nelse return 0;\nfi\n}\n"
    expected_check_match="check_match()\n{\nMATCH_TIME=\"`echo $MATCH | awk '{ printf \"%s%s%s%s%s%s\",substr($1,1,4),substr($1,6,2),substr($1,9,2),substr($1,12,2),substr($1,15,2),substr($1,18,2) }'`\"\nif [ $SCRIPT_TIME -le $MATCH_TIME ];\nthen\nreturn 1;\nelse\nreturn 0;\nfi\n}\n"
    expected_atypical="is_atypical_server_up()\n{\nif [ \"$SCONTEXT\" != \"NULL\" ];\nthen\nCHKLOG=\"$SCONTEXT_$SLOGNAME.log\"\nelse\nCHKLOG=\"$SLOGNAME.log\"\nfi\nMATCH=\nfor st in $RETRY_SERIES\ndo\nsleep $st\n$GREP \"$SERVER_UP\" \"$LOGDIR/$CHKLOG\" > /dev/null 2>&1\nif [ \"$?\" -eq 0 ];\nthen\n{\nif [ -f $SERVER_PID_FILE ];\nthen\n{\npid=`cat $SERVER_PID_FILE`\nkill -0 $pid >/dev/null 2>&1\nif [ $? -eq 0 ]; then\nreturn 1;\nelse\nreturn 0;\nfi\n}\nelse\ncontinue;\nfi\n}\nfi\ndone\nreturn 0;\n}\n"
    size=ENVIRON["S94_SOURCE_BYTES"]
    if(size !~ /^[0-9]+$/ || (size+0!=length(f_original_text) && size+0!=length(f_original_text)-1))return
    n=split(f_text,f_sr_lines,"\n")
    for(i=1;i<=n;i++) {
        s=f_service_readiness_line(f_sr_lines[i]);if(s=="")continue
        if(s ~ /^(is_server_up|check_match|is_atypical_server_up)[[:space:]]*\(\)$/) {
            name=s;sub(/[[:space:]]*\(\)$/,"",name)
            f_sr_count[name]++;f_sr_start[name]=i
            current=name;depth=0;f_sr_code[current]=name "()\n";continue
        }
        if(current!="") {
            f_sr_code[current]=f_sr_code[current] s "\n"
            if(s=="{")depth++
            if(s=="}" && --depth==0) {f_sr_end[current]=i;current=""}
        }
        if(s ~ /^(GREP|TAIL|RETRY_SERIES|SCRIPT_TIME)=/) {
            k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+2)
            f_sr_macro_count[k]++;f_sr_macro_line[k]=i
            if(k=="SCRIPT_TIME")f_sr_macro_valid[k]=rhs=="`date +%Y%m%d%H%M%S`"
            else if(f_shell_rhs(rhs) && !f_shell_dynamic) {
                value=f_shell_value
                if(k=="GREP")f_sr_macro_valid[k]=(value ~ /^(\/(usr\/)?bin\/)?grep( -a)?$/)
                if(k=="TAIL")f_sr_macro_valid[k]=(value ~ /^(\/(usr\/)?bin\/)?tail -n $/)
                if(k=="RETRY_SERIES")f_sr_macro_valid[k]=(value ~ /^[0-9]+( [0-9]+)*$/ && length(value)<512)
            }
        }
    }
    if(f_sr_count["is_atypical_server_up"]==1 && f_sr_code["is_atypical_server_up"]==expected_atypical)
        f_startup_statement("readiness_effects_contract","",f_sr_start["is_atypical_server_up"],"is_atypical_server_up",",\"contract\":\"sas_atypical_pid_log_effects_v1\",\"written_variables\":[\"CHKLOG\",\"MATCH\",\"st\",\"pid\"],\"complete_probe_source\":true,\"runtime_executed\":false,\"logs_read\":false,\"probe_end_line\":" f_sr_end["is_atypical_server_up"])
    if(f_sr_count["is_server_up"]!=1 || f_sr_count["check_match"]!=1 ||
       f_sr_code["is_server_up"]!=expected_is_server_up || f_sr_code["check_match"]!=expected_check_match)return
    for(k in f_sr_macro_count)if(f_sr_macro_count[k]!=1 || !f_sr_macro_valid[k])return
    if(f_sr_macro_count["GREP"]!=1 || f_sr_macro_count["TAIL"]!=1 ||
       f_sr_macro_count["RETRY_SERIES"]!=1 || f_sr_macro_count["SCRIPT_TIME"]!=1)return
    extra=",\"contract\":\"sas_pid_log_success_path_v1\",\"success_exit_status\":1,\"runtime_executed\":false,\"logs_read\":false" \
          ",\"complete_probe_source\":true,\"successful_path_only\":true,\"probe_end_line\":" f_sr_end["is_server_up"] \
          ",\"check_function_line\":" f_sr_start["check_match"] ",\"check_function_end_line\":" f_sr_end["check_match"] \
          ",\"macro_lines\":{\"GREP\":" f_sr_macro_line["GREP"] ",\"TAIL\":" f_sr_macro_line["TAIL"] \
          ",\"RETRY_SERIES\":" f_sr_macro_line["RETRY_SERIES"] ",\"SCRIPT_TIME\":" f_sr_macro_line["SCRIPT_TIME"] "}"
    f_startup_statement("readiness_success_contract","",f_sr_start["is_server_up"],"is_server_up",extra)
}

function f_startup_statement(kind,text,line,context,details) {
    f_emit("sas.startup.statements", "{\"kind\":" jquote(kind) ",\"text\":" jquote(text) ",\"function\":" jquote(context) details "}",
           "literal_source_not_executed", "Selected startup source statement; not executed", line)
}

# Only these technical declarations can participate in a static startup path.
# Invalid definitions export the variable name, never their omitted contents.
function f_startup_variable(k) {
    return k ~ /^(LEVELDIR|SCRIPTDIR|MYPATH|SCRIPT_PRE|SCRIPT_MID|SERVERUSER|STARTCMD|STOPCMD|RESTARTCMD|STATUSCMD|OSTYPE|ENABLED|PID_FILE|IS_UP|Logmsg|SLOGNAME|LOGDIR|SERVER_UP|SERVER_PID_FILE|SCONTEXT|GREP|TAIL|RETRY_SERIES|SCRIPT_TIME|[A-Z][A-Z0-9_]*_(DIR|CMD|CMD_LOG|LOGS|CONTEXT|ENABLED))$/
}

function f_startup_command_binding(k,rhs,line,context,platform,anchor,    v,a,n,i,types) {
    if(k!="GREP" && k!="TAIL")return
    if(!f_shell_rhs(rhs) || f_shell_dynamic)return
    v=f_shell_value
    if(k=="GREP" && v !~ /^(\/(usr\/)?bin\/)?grep( -a)?$/)return
    if(k=="TAIL" && v !~ /^(\/(usr\/)?bin\/|\/usr\/xpg4\/bin\/)?tail -n[ ]+$/)return
    types="";n=split(platform,a,"|")
    for(i=1;i<=n;i++)if(a[i]!="")types=(types) (types!=""?",":"") jquote(a[i])
    f_startup_statement("readonly_command_binding","",line,context,",\"name\":" jquote(k) ",\"command\":" jquote(tolower(k)) ",\"platform_types\":[" types "],\"platform_guard_line\":" (anchor?anchor:"null") ",\"runtime_executed\":false")
}

# Exactly one literal technical path selection for a configured OS. This is
# not general conditional assignment evaluation; both arms must be present.
function f_startup_platform_choice(first,total,context,    s,j,n,a,k,rhs,name,yes,no,platform) {
    s=f_trim(f_lines[first])
    if(s !~ /^if \[ "\$OSTYPE" = "[A-Za-z0-9_-]+" \];([ ]*then)?$/)return 0
    platform=s;sub(/^if \[ "\$OSTYPE" = "/,"",platform);sub(/".*/,"",platform)
    n=0
    for(j=first+1;j<=total && j<first+10;j++) {
        s=f_service_readiness_line(f_lines[j]);if(s=="" || s=="then")continue
        if(!f_service_source_safe(s))return 0
        n++
        if(n==1 || n==3) {
            if(s !~ /^[A-Za-z_][A-Za-z0-9_]*=/)return 0
            k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+2)
            if(k!="PIDFILE" && k!~/^[A-Z][A-Z0-9_]*_CMD$/)return 0
            if((index(rhs,"'") && index(rhs,"$")) || rhs ~ /\\\$/ || !f_shell_rhs(rhs) || !f_startup_expression(f_shell_value) || f_shell_value !~ /^(\/|\$)/)return 0
            if(n==1) {name=k;yes=f_shell_value}
            else {if(k!=name)return 0;no=f_shell_value}
        } else if(n==2) {if(s!="else")return 0}
        else if(n==4) {
            if(s!="fi")return 0
            f_startup_statement("platform_choice_assignment","",first,context,",\"variable\":" jquote(name) ",\"platform\":" jquote(platform) ",\"yes_expression\":" jquote(yes) ",\"no_expression\":" jquote(no) ",\"end_line\":" j ",\"runtime_executed\":false")
            return j
        }
    }
    return 0
}

function f_startup_output_only(s,    rhs) {
    if(s !~ /^echo[[:space:]]+/ || !f_service_source_safe(s))return 0
    rhs=s;sub(/^echo[[:space:]]+/,"",rhs);sub(/;$/, "",rhs)
    return f_startup_safe_assignment(rhs)
}

function f_startup_instance_case(first,total,context,    s,j,selector,pattern,arms,ends) {
    if(context=="")return 0
    s=f_trim(f_lines[first]);if(s !~ /^case "\$[A-Za-z_][A-Za-z0-9_]*" in$/)return 0
    selector=s;sub(/^case "\$/,"",selector);sub(/" in$/,"",selector)
    for(j=first+1;j<=total && j<first+100;j++) {
        s=f_service_readiness_line(f_lines[j]);if(s=="")continue
        if(s ~ /^[A-Za-z0-9_]+[*][)]$/) {
            arms++;if(arms!=1)return 0
            pattern=s;sub(/[)]$/,"",pattern);f_case_arm_line=j
        } else if(s==";;")ends++
        else if(s=="esac") {
            if(arms!=1 || ends!=1)return 0
            f_case_end_line=j
            f_startup_statement("instance_case","",first,context,",\"selector\":" jquote(selector) ",\"pattern\":" jquote(pattern) ",\"case_end_line\":" j ",\"condition_evaluated\":false")
            return f_case_arm_line
        } else if(s ~ /^case[[:space:]]/ || s ~ /^[^[:space:]]+[)]$/ || s ~ /^;[;&]/)return 0
    }
    return 0
}

# Selected read-only log bookkeeping. Values are deliberately not evaluated;
# only the variable written and exact technical input expression are retained.
function f_startup_readonly_observation(s,line,context,    k,rhs,path,operation,prefix,suffix) {
    if(!f_service_source_safe(s))return 0
    if(s=="rc=$?") {
        f_startup_statement("runtime_scalar_assignment","",line,context,",\"variable\":\"rc\",\"operation\":\"last_exit_status\",\"runtime_executed\":false")
        return 1
    }
    if(s ~ /^sleep \$st;?$/) {
        f_startup_statement("runtime_sleep","",line,context,",\"variable\":\"st\",\"runtime_executed\":false")
        return 1
    }
    if(s ~ /^echo `date` - \$\(basename "\$0"\) \$STARTCMD >> /) {
        path=s;sub(/^echo `date` - \$\(basename "\$0"\) \$STARTCMD >> /,"",path)
        if((index(path,"'") && index(path,"$")) || path ~ /\\\$/ || !f_shell_rhs(path) || !f_startup_expression(f_shell_value))return 0
        f_startup_statement("runtime_output","",line,context,",\"path_expression\":" jquote(f_shell_value) ",\"contract\":\"service_timestamp_output_v1\",\"runtime_executed\":false")
        return 1
    }
    if(s ~ /^(MYMARK|ROLLMARK|ROLLCHK)=`.*`$/) {
        k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+3,length(s)-length(k)-3)
        path="";operation=""
        if(k=="MYMARK" && rhs ~ /^cat .* \| wc -l$/) {
            path=rhs;sub(/^cat /,"",path);sub(/ \| wc -l$/,"",path);operation="log_line_count"
        } else if(k=="MYMARK" && rhs=="expr $MYMARK + 1")operation="next_log_line"
        else if((k=="ROLLMARK" || k=="ROLLCHK") && rhs ~ /^ls -l /) {
            path=rhs;sub(/^ls -l /,"",path);operation="log_size_record"
        } else if((k=="ROLLMARK" || k=="ROLLCHK") && rhs=="echo $" k " | tr -s ' ' | cut -d ' ' -f 5")operation="log_size_field"
        if(operation=="")return 0
        if(path!="") {
            if((index(path,"'") && index(path,"$")) || path ~ /\\\$/ || !f_shell_rhs(path) || !f_startup_expression(f_shell_value))return 0
            path=f_shell_value
        }
        f_startup_statement("runtime_log_assignment","",line,context,",\"variable\":" jquote(k) ",\"operation\":" jquote(operation) ",\"path_expression\":" jquote(path) ",\"runtime_executed\":false")
        return 1
    }
    prefix="$TAIL +${MYMARK} ";suffix=" | $GREP \"Server startup in .* milliseconds\" >/dev/null 2>&1"
    sub(/[[:space:]]*;$/, "",s)
    if(index(s,prefix)==1 && length(s)>length(prefix)+length(suffix) && substr(s,length(s)-length(suffix)+1)==suffix) {
        path=substr(s,length(prefix)+1,length(s)-length(prefix)-length(suffix))
        if((index(path,"'") && index(path,"$")) || path ~ /\\\$/ || !f_shell_rhs(path) || !f_startup_expression(f_shell_value))return 0
        f_startup_statement("runtime_log_match","",line,context,",\"path_expression\":" jquote(f_shell_value) ",\"contract\":\"server_startup_log_match_v1\",\"runtime_executed\":false")
        return 1
    }
    return 0
}

# Two exact generated status idioms: an already-online short circuit and the
# bounded same-script readiness loop. Neither the command nor sleep is run.
function f_startup_status_block(first,total,context,    j,s,n,path,readiness,rhs,a,items,k,tail) {
    s=f_trim(f_lines[first]);readiness=s ~ /^RETRY_SERIES=/
    if(!readiness && s !~ /^CMDSTAT=`/)return 0
    n=0;tail=0
    for(j=first;j<=total && j<first+100;j++) {
        s=f_trim(f_lines[j]);if(s=="" || s ~ /^#/)continue
        sub(/[[:space:]]+#.*/,"",s);s=f_trim(s)
        if(s=="{" || s=="}" || s=="then" || s=="do")continue
        if(!f_service_source_safe(s))return 0
        sub(/;[[:space:]]*then$/, "",s);sub(/;$/, "",s)
        n++
        if(readiness && n==1) {
            rhs=s;sub(/^RETRY_SERIES=/,"",rhs)
            if(!f_shell_rhs(rhs) || f_shell_dynamic || f_shell_value !~ /^[0-9]+( [0-9]+)*$/)return 0
            items=split(f_shell_value,a," ");if(items>64)return 0
            for(k=1;k<=items;k++)if(a[k]+0<1 || a[k]+0>3600)return 0
            continue
        }
        if(readiness && n==2) {if(s!="MATCH=")return 0;continue}
        if(readiness && n==3) {if(s!="for st in $RETRY_SERIES")return 0;continue}
        if((!readiness && n==1) || (readiness && n==4)) {
            if(s !~ /^CMDSTAT=`[^`]+ status 2>&1`$/)return 0
            path=s;sub(/^CMDSTAT=`/,"",path);sub(/ status 2>&1`$/,"",path)
            if(!f_startup_expression(path) || path !~ /^(\/|\$)/)return 0
            continue
        }
        if((!readiness && n==2) || (readiness && n==5)) {
            if(s!="if [[ \"$CMDSTAT\" == *\"online\"* ]]")return 0
            continue
        }
        if(!readiness) {
            if(n==3 && !f_startup_output_only(s))return 0
            if(n==4 && s!="return 0")return 0
            if(n==5) {
                if(s!="fi")return 0
                f_startup_statement("runtime_status_guard","",first,context,",\"path_expression\":" jquote(path) ",\"result_variable\":\"CMDSTAT\",\"contract\":\"same_script_online_probe_v1\",\"runtime_executed\":false,\"end_line\":" j)
                return j
            }
            continue
        }
        if(n==6 && s!="MATCH=yes")return 0
        if(n==7 && s!="break")return 0
        if(n==8 && s!="else")return 0
        if(n==9 && !f_startup_output_only(s))return 0
        if(n==10 && s!="sleep $st")return 0
        if(n==11 && s!="fi")return 0
        if(n==12 && s!="done")return 0
        if(n==13 && s!="if [ -z \"$MATCH\" ]")return 0
        if(n>=14) {
            if(tail==0 && f_startup_output_only(s) && n<19)continue
            if(tail==0 && s=="return 1")tail=1
            else if(tail==1 && s=="fi")tail=2
            else if(tail==2 && s=="return 0") {
                f_startup_statement("runtime_status_readiness","",first,context,",\"path_expression\":" jquote(path) ",\"result_variable\":\"CMDSTAT\",\"written_variables\":[\"CMDSTAT\",\"RETRY_SERIES\",\"MATCH\",\"st\"],\"contract\":\"same_script_online_probe_v1\",\"success_exit_status\":0,\"runtime_executed\":false,\"end_line\":" j)
                return j
            } else return 0
        }
    }
    return 0
}

function f_startup_pid_block(first,total,context,    j,s,n,a,line,path,readpath,variant,logcall,literalcall,diagnostic) {
    # Exact generated same-service already-running probe. Its inactive/success
    # paths are modeled later; neither cat nor kill is executed by the parser.
    if(f_trim(f_lines[first]) !~ /^if[[:space:]]+\[[[:space:]]+-r[[:space:]]/)return 0
    n=0
    for(j=first;j<=total && j<first+32;j++) {
        s=f_trim(f_lines[j]);if(s=="" || s ~ /^#/ || s=="{" || s=="}" || s=="then")continue
        if(!safe(s) || s ~ /password|secret|credential|token/)return 0
        sub(/;?[[:space:]]+#.*/,"",s);sub(/;?[[:space:]]*then$/, "",s);sub(/;$/, "",s);s=f_trim(s)
        a[++n]=s;line[n]=j
        if(n==1) {
            if(s !~ /^if \[ -r .* \]$/)return 0
            path=s;sub(/^if \[ -r /,"",path);sub(/ \]$/,"",path)
            if((index(path,"'") && index(path,"$")) || path ~ /\\\$/)return 0
            if(!f_shell_rhs(path) || !f_startup_expression(f_shell_value))return 0
            path=f_shell_value
        }
        if(n==2) {
            if(s !~ /^pid=`(cat |head -n 1 ).*`$/)return 0
            readpath=s;sub(/^pid=`(cat |head -n 1 )/,"",readpath);sub(/`$/,"",readpath)
            if((index(readpath,"'") && index(readpath,"$")) || readpath ~ /\\\$/)return 0
            if(!f_shell_rhs(readpath) || f_shell_value!=path)return 0
        }
        if(n==3 && s !~ /^kill -0 \$pid[[:space:]]*>[[:space:]]*\/dev\/null[[:space:]]+2>&1$/)return 0
        if(n==4 && s!="if [ $? -eq 0 ]" && s!="if [ \"$?\" -eq 0 ]")return 0
        if(n==5) {
            if(s=="return 0")variant="short_circuit"
            else if(s=="IS_UP=\"true\"")variant="state"
            else if(s ~ /^\$Logmsg "\$[A-Za-z_][A-Za-z0-9_]*"$/) {logcall=1;continue}
            else if(f_startup_output_only(s)) {logcall=1;literalcall=1;continue}
            else return 0
        }
        if(n==6 && logcall) {
            if(!literalcall && s=="else")diagnostic=1
            else if(literalcall && s=="return 0")variant="short_circuit"
            else if(s=="IS_UP=\"true\"")variant="state"
            else return 0
        }
        if(diagnostic) {
            if((n==7 || n==10) && s !~ /^\$Logmsg "\$[A-Za-z_][A-Za-z0-9_]*"$/)return 0
            if((n==8 || n==11) && s!="fi")return 0
            if(n==9 && s!="else")return 0
            if(n==11) {
                f_startup_statement("runtime_pid_diagnostic","",first,context,",\"path_expression\":" jquote(path) ",\"log_helper\":\"$Logmsg\",\"runtime_executed\":false,\"end_line\":" j)
                return j
            }
            continue
        }
        if(n==6+logcall && s!="fi")return 0
        if(n==7+logcall) {
            if(s!="fi")return 0
            f_startup_statement("runtime_pid_guard","",first,context,",\"path_expression\":" jquote(path) ",\"variant\":" jquote(variant) ",\"log_helper\":" (logcall && !literalcall?"\"$Logmsg\"":"null") ",\"runtime_executed\":false,\"end_line\":" j)
            return j
        }
    }
    return 0
}

function f_startup_safe_assignment(rhs,    rest) {
    if(!f_shell_rhs(rhs))return 0
    rest=f_shell_value
    gsub(/\$\{[A-Za-z_][A-Za-z0-9_]*\}|\$[A-Za-z_][A-Za-z0-9_]*/,"",rest)
    return !f_shell_dynamic || rest !~ /[$}{]/
}

function f_startup_identity_block(first,total,    j,s,n,a) {
    if(f_trim(f_lines[first])!="if [ `$WHOAMI` != \"$SERVERUSER\" ];")return 0
    n=0
    for(j=first+1;j<=total && j<first+10;j++) {
        s=f_trim(f_lines[j]);if(s=="" || s ~ /^#/ || s=="then" || s=="{" || s=="}")continue
        a[++n]=s
        if(n==1 && s!="su \"$SERVERUSER\" -c \"$0 $1\"")return 0
        if(n==2 && s!="exit $?")return 0
        if(n==3) {
            if(s!="fi")return 0
            f_startup_statement("controller_identity_guard","",first,"",",\"runtime_executed\":false,\"same_controller_arguments\":true")
            return j
        }
    }
    return 0
}

function f_startup_platform_block(first,total,    j,s,k,rhs,a,n,q,patterns,arm,normal) {
    if(f_trim(f_lines[first])!="case \"$OSTYPE\" in")return 0
    for(j=first+1;j<=total && j<first+80;j++) {
        s=f_trim(f_lines[j]);if(s=="" || s ~ /^#/)continue
        if(s=="esac") {
            if(patterns=="")return 0
            f_startup_statement("platform_guard","",first,"",",\"allowed_types\":[" patterns "],\"runtime_executed\":false")
            return j
        }
        if(s==";;") {arm="";continue}
        if(s ~ /^[A-Za-z0-9_|*[:space:]-]+[)]$/) {
            arm=s;sub(/[)]$/,"",arm);gsub(/[[:space:]]/,"",arm)
            if(arm!="*") {
                n=split(arm,a,"|")
                for(q=1;q<=n;q++) {
                    if(a[q]!~/^[A-Za-z0-9_-]+$/)return 0
                    patterns=(patterns) (patterns!=""?",":"") jquote(a[q])
                }
            }
            continue
        }
        if(arm=="*") {
            if(s=="exit 1" || s=="echo" || (s ~ /^echo[[:space:]]/ && s !~ /[`;&|<>]/ && safe(s)))continue
            return 0
        }
        if(arm=="" || s!~/^(WHOAMI|TAIL|GREP)=/)return 0
        k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+2)
        if(!f_shell_rhs(rhs) || f_shell_dynamic)return 0
        if(k=="WHOAMI" && f_shell_value !~ /^(\/usr\/bin\/|\/bin\/)?whoami$/)return 0
        if(k=="TAIL" && f_shell_value !~ /^(\/usr\/bin\/|\/usr\/xpg4\/bin\/|\/bin\/)?tail -n[ ]+$/)return 0
        if(k=="GREP" && f_shell_value !~ /^(\/usr\/bin\/|\/bin\/)?grep( -a)?$/)return 0
        f_startup_command_binding(k,rhs,j,"",arm,first)
    }
    return 0
}

function f_startup_invalid_assignment(s,line,context,    name) {
    name=s;sub(/^(export|local|readonly)[[:space:]]+/,"",name)
    if(name !~ /^[A-Za-z_][A-Za-z0-9_]*=/)return
    sub(/=.*/,"",name)
    if(f_startup_variable(name)) {
        f_startup_conflict[name]=1
        f_startup_statement("assignment_unresolved","",line,context,",\"variable\":" jquote(name) ",\"reason\":\"unsupported_or_sensitive_definition\"")
    }
}

# Recognize a small source grammar, not a Shell evaluator. Conditions retain
# their expressions and are NEVER reported as having passed on this host.
function f_startup_guard(s,line,context,    test,op,path,a,n,left,right,neg) {
    if (s !~ /^if[[:space:]]+\[[[:space:]]/ || s !~ /[[:space:]]\][[:space:]]*;?([[:space:]]*then)?$/) return 0
    test=s;sub(/^if[[:space:]]+\[[[:space:]]+/,"",test)
    sub(/[[:space:]]+\][[:space:]]*;?([[:space:]]*then)?$/,"",test)
    neg=test ~ /^![[:space:]]/;if(neg)sub(/^![[:space:]]+/,"",test)
    if(test ~ /^-z[[:space:]]+"?\$[A-Za-z_][A-Za-z0-9_]*"?$/) {
        left=test;sub(/^-z[[:space:]]+/,"",left);left=f_unquote(left)
        f_startup_statement("list_condition",s,line,context,",\"list_variable\":" jquote(substr(left,2)) ",\"nonempty\":" (neg?"true":"false") ",\"condition_evaluated\":false")
        return 1
    }
    if(test ~ /^-[xrdf][[:space:]]/) {
        op=substr(test,1,2);path=test;sub(/^-[xrdf][[:space:]]+/,"",path)
        if((index(path,"'") && index(path,"$")) || path ~ /\\\$/)return 0
        if(!f_shell_rhs(path) || !f_startup_expression(f_shell_value))return 0
        path=f_shell_value;if(path !~ /^(\/|\$)/)return 0
        f_guard_line[++f_guard_count]=line;f_guard_path[f_guard_count]=path
        f_guard_test[f_guard_count]=op;f_guard_negated[f_guard_count]=neg
        f_startup_statement("file_guard",s,line,context,",\"test\":" jquote(op) ",\"path_expression\":" jquote(path) ",\"negated\":" (neg?"true":"false") ",\"condition_evaluated\":false")
        return 1
    }
    if(neg)return 0
    n=split(test,a,/[[:space:]]+/);if(n!=3)return 0
    left=f_unquote(a[1]);op=a[2];right=f_unquote(a[3])
    if((left=="$rc" && op=="-ne" && right=="0") || (left=="$ROLLCHK" && op=="-lt" && right=="$ROLLMARK")) {
        if(a[1] ~ /'/ || a[3] ~ /'/)return 0
        f_startup_statement("runtime_condition","",line,context,",\"condition_evaluated\":false")
        return 1
    }
    if(!((left ~ /^\$\{?[A-Za-z_][A-Za-z0-9_]*\}?$/ && op ~ /^(=|!=)$/ && right ~ /^[A-Za-z0-9_.-]+$/) ||
         (left=="$OSTYPE" && op=="=" && right ~ /^(rhel|aix|zos|linux)$/) ||
         (left=="$IS_UP" && op=="=" && right ~ /^(true|false)$/) ||
         (left=="$?" && op ~ /^-(eq|ne)$/ && right ~ /^[0-9]+$/)))return 0
    f_startup_statement("condition",s,line,context,",\"left_expression\":" jquote(left) ",\"operator\":" jquote(op) ",\"right_literal\":" jquote(right) ",\"condition_evaluated\":false")
    return 1
}

function f_startup_enumeration(s,line,context,    k,body,a,n,path,pattern) {
    if(s !~ /^[A-Za-z_][A-Za-z0-9_]*=`cd[[:space:]]/ || substr(s,length(s),1)!="`")return 0
    k=s;sub(/=.*/,"",k);body=substr(s,length(k)+3,length(s)-length(k)-3)
    n=split(body,a,";");if(n!=2)return 0
    path=a[1];sub(/^cd[[:space:]]+/,"",path);path=f_trim(path)
    if(!f_shell_rhs(path) || !f_startup_expression(f_shell_value))return 0
    path=f_shell_value;if(path !~ /^(\/|\$)/)return 0
    pattern=f_trim(a[2]);if(pattern !~ /^(\/bin\/)?echo[[:space:]]/)return 0
    sub(/^(\/bin\/)?echo[[:space:]]+/,"",pattern)
    if(pattern !~ /^[A-Za-z0-9_.?*-]+$/)return 0
    f_startup_statement("instance_enumeration",s,line,context,",\"result_variable\":" jquote(k) ",\"directory_expression\":" jquote(path) ",\"pattern\":" jquote(pattern) ",\"enumeration_executed\":false")
    return 1
}

function f_startup_instance_loop(s,line,context,    a,n,iterator,list) {
    # Retain only a literal iterator over one variable, never shell expansion.
    if(s !~ /^for[[:space:]]+[A-Za-z_][A-Za-z0-9_]*[[:space:]]+in[[:space:]]+\$[A-Za-z_][A-Za-z0-9_]*;?([[:space:]]+do)?$/)return 0
    n=split(s,a,/[[:space:]]+/);iterator=a[2];list=a[4]
    sub(/^\$/, "",list);sub(/;$/, "",list)
    f_startup_statement("instance_loop","for",line,context,",\"iterator\":" jquote(iterator) ",\"list_variable\":" jquote(list) ",\"loop_executed\":false")
    return 1
}

function f_startup_list_assignment(s,line,context,    k,rhs,a,n,left,right,member) {
    if(s !~ /^[A-Za-z_][A-Za-z0-9_]*=".*"$/)return 0
    k=s;sub(/=.*/,"",k);rhs=substr(s,length(k)+3,length(s)-length(k)-3)
    if(rhs=="") {
        f_startup_statement("list_initialization","",line,context,",\"result_variable\":" jquote(k))
        return 1
    }
    n=split(rhs,a," ");if(n!=2)return 0
    left=a[1];right=a[2]
    if(left=="$" k)member=right
    else if(right=="$" k)member=left
    else return 0
    if(member !~ /^\$?[A-Za-z_][A-Za-z0-9_]*$/)return 0
    f_startup_statement("list_member_declaration","",line,context,",\"result_variable\":" jquote(k) ",\"member_expression\":" jquote(member) ",\"assignment_executed\":false")
    return 1
}

function f_startup_resolve(value,    step,token,name,line) {
    f_startup_definition_lines=""
    for(step=0;step<32 && match(value,/\$\{?[A-Za-z_][A-Za-z0-9_]*\}?/);step++) {
        token=substr(value,RSTART,RLENGTH);name=token;sub(/^\$\{?/,"",name);sub(/\}$/, "",name)
        if (!(name in f_startup_vars) || f_startup_conflict[name]) return ""
        line=f_startup_var_lines[name]
        f_startup_definition_lines=(f_startup_definition_lines) (f_startup_definition_lines!=""?",":"") line
        value=substr(value,1,RSTART-1) f_startup_vars[name] substr(value,RSTART+RLENGTH)
    }
    return value !~ /[$}{]/ ? value : ""
}

# These are candidate filesystem observations, not interpreted conditions.
# The processing engine must independently expand the reached exact guard and
# match its source/hash/line before consuming an observation. Only descendants
# of the captured controller directory can be probed; no glob or shell runs.
function f_startup_guard_candidates(    destination,parent,i,path,step,token,name) {
    destination=ENVIRON["S94_STARTUP_GUARDS"]
    if(destination=="" || f_error || f_guard_count>512)return
    parent=source;sub(/\/[^\/]+$/,"",parent)
    for(i=1;i<=f_guard_count;i++) {
        path=f_guard_path[i]
        for(step=0;step<32 && match(path,/\$\{?[A-Za-z_][A-Za-z0-9_]*\}?/);step++) {
            token=substr(path,RSTART,RLENGTH);name=token;sub(/^\$\{?/,"",name);sub(/\}$/, "",name)
            if(!(name in f_guard_vars) || f_guard_conflict[name]) {path="";break}
            path=substr(path,1,RSTART-1) f_guard_vars[name] substr(path,RSTART+RLENGTH)
        }
        if(length(path)>4096 || path !~ /^\/[A-Za-z0-9_.\/:+-]+$/ || path ~ /\/\.\.?($|\/)/ ||
           index(path,parent "/")!=1 || !f_service_source_safe(path))continue
        print f_guard_line[i] "\t" f_guard_test[i] "\t" (f_guard_negated[i]?"true":"false") "\t" path >> destination
    }
    close(destination)
}

function f_startup_command(s,    space,path,action,tail,redirect,pos) {
    # Only path + action, optionally redirected to /dev/null. Arbitrary args,
    # credentials, hooks, substitutions and other output targets are not copied.
    space=index(s," ");if(!space) return 0
    path=substr(s,1,space-1);tail=f_trim(substr(s,space+1))
    sub(/[[:space:]]*>[[:space:]]*\/dev\/null([[:space:]]+2>&1)?[[:space:]]*;?$/, "",tail)
    # Standard Web controllers append to their instance execution log. Retain
    # only the script/action; accept a literal technical output path, no args
    # or command substitution. The redirect is never performed or followed.
    pos=match(tail,/[[:space:]]+>>?[[:space:]]*/)
    if(pos) {
        redirect=substr(tail,RSTART+RLENGTH)
        sub(/[[:space:]]+2>&1[[:space:]]*;?$/, "",redirect)
        sub(/;$/, "",redirect)
        if(!f_shell_rhs(f_trim(redirect)) || !f_startup_expression(f_shell_value) || f_shell_value !~ /^(\/|\$)/)return 0
        tail=substr(tail,1,pos-1)
    }
    sub(/;$/, "",tail);action=f_trim(tail)
    if((index(path,"'") && index(path,"$")) || path ~ /\\\$/)return 0
    if (!f_shell_rhs(path) || !f_startup_expression(f_shell_value)) return 0
    path=f_shell_value
    if (!(path ~ /^\// || path ~ /^\$/)) return 0
    if (action !~ /^(start|stop|restart|status|reload|\$\{?(STARTCMD|STOPCMD|RESTARTCMD|STATUSCMD)\}?)$/) return 0
    f_startup_path=path;f_startup_action=action
    return 1
}

function f_startup(    n,i,s,name,k,rhs,value,context,depth,pending,global_control,seen_start,closed,bad,start_count,j,path,action,refs,obj,dispatch,arm,invoked,external,flow_depth,projection_bad,projection_external,entry,global_braces,start_returned,case_end) {
    if (index(f_text,"<<")) {
        f_partial=1
        f_emit("sas.startup.assessment", "{\"complete\":false,\"reason\":\"here_document_not_interpreted\"}", "collection_execution", "Startup source requires review",1,"inferred")
        return
    }
    n=split(f_text,f_lines,"\n")
    for(i=1;i<=n;i++) {
        s=f_trim(f_lines[i]);if(s=="" || s ~ /^#/)continue
        if(f_shell_continues(s) || f_shell_open_quote!="") {
            f_partial=1
            f_emit("sas.startup.assessment","{\"complete\":false,\"reason\":\"multiline_shell_syntax_requires_source_review\"}",
                   "collection_execution","Startup source not interpreted",i,"inferred")
            return
        }
    }
    for(i=1;i<=n;i++) {
        s=f_trim(f_lines[i]);if(s=="" || s ~ /^#/) continue
        # Generated mid-tier controllers annotate closing braces (e.g. Probe).
        # Losing that brace would attribute all following functions to its body.
        # Strip only this unambiguous comment form, never general quoted text.
        if(s ~ /^[{}][[:space:]]+#/)s=substr(s,1,1)
        if(s ~ /^(fi|done|esac);?[[:space:]]+#/)sub(/[[:space:]]+#.*/,"",s)
        # Classify the operation before omitting sensitive arguments. A hidden
        # source/eval still invalidates an effective startup membership proof.
        if(s ~ /^(\.|source|eval)[[:space:]]/) {
            if(context=="") {projection_external=1;external=1}
            f_startup_statement("external_source_or_eval","",i,context,",\"reason\":\"external_or_evaluated_shell_not_interpreted\"")
        }
        if(!safe(s) || tolower(s) ~ /password|passwd|metapass|secret|token|credential|private.?key/) {
            f_startup_invalid_assignment(s,i,context)
            f_startup_statement("unresolved_effect","",i,context)
            f_omitted++;if(context=="start_servers")bad=1;continue
        }
        if(context=="" && s=="case \"$1\" in" && global_control==0)dispatch=1
        if(context=="" && dispatch && global_control==1 && s=="start)")arm=1
        if(context=="" && dispatch && (s==";;" || s=="esac"))arm=0
        if(context=="" && dispatch && arm && global_control==1 && s ~ /^start_servers;?$/) {
            invoked=1;entry++
            f_startup_statement("entry_dispatch",s,i,context,",\"target\":\"start_servers\",\"action\":\"start\",\"condition_evaluated\":false")
        }
        if(context=="" && dispatch && global_control==1 && s=="esac")dispatch=0
        if(context=="" && dispatch && global_control==1 && s ~ /^[A-Za-z0-9_*|]+[)]$/) {
            f_startup_statement("dispatch_arm","",i,context);continue
        }
        if(s ~ /^[A-Za-z_][A-Za-z0-9_]*[[:space:]]*\(\)[[:space:]]*\{?$/) {
            name=s;sub(/[[:space:]]*\(\).*/,"",name)
            if(context!="") {bad=1;projection_bad=1;f_startup_statement("projection_gap","",i,context,",\"reason\":\"nested_function\"");f_omitted++;continue}
            if(f_startup_function_seen[name]++ || global_control>0) {projection_bad=1;f_startup_statement("projection_gap","",i,context,",\"reason\":\"duplicate_or_conditional_function\"")}
            context=name;depth=s ~ /\{$/?1:0;pending=depth==0
            flow_depth=0
            if(context=="start_servers") {if(seen_start++ || global_control>0)bad=1}
            f_startup_statement("function",s,i,context);continue
        }
        if(context!="" && s=="{") {depth++;pending=0;f_startup_statement("block",s,i,context);continue}
        if(context=="" && s=="{") {global_braces++;continue}
        if(context=="" && s=="}" && global_braces>0) {global_braces--;continue}
        if(context!="" && s=="}") {
            f_startup_statement("block",s,i,context);depth--
            if(depth==0) {if(flow_depth) {projection_bad=1;f_startup_statement("projection_gap","",i,context,",\"reason\":\"unbalanced_function_control\",\"control_depth\":" flow_depth)};if(context=="start_servers")closed=1;context=""}
            continue
        }
        if(context=="start_servers" && start_returned)bad=1
        if(s ~ /^if \[ "\$[A-Za-z_][A-Za-z0-9_]*" = "\*" \]; then [A-Za-z_][A-Za-z0-9_]*=""; fi$/) {
            name=s;sub(/^if \[ "\$/,"",name);sub(/".*/,"",name)
            value=s;sub(/^.*; then /,"",value);sub(/=.*/,"",value)
            if(name==value) {
                f_startup_statement("list_no_match_guard","",i,context,",\"result_variable\":" jquote(name))
                if(context=="start_servers")bad=1
                continue
            }
        }
        if(context=="") {
            j=f_startup_identity_block(i,n)
            if(j) {i=j;continue}
            j=f_startup_platform_block(i,n)
            if(j) {i=j;continue}
        }
        j=f_startup_pid_block(i,n,context)
        if(j) {i=j;if(context=="start_servers")bad=1;continue}
        j=f_startup_status_block(i,n,context)
        if(j) {i=j;if(context=="start_servers")bad=1;continue}
        j=f_startup_platform_choice(i,n,context)
        if(j) {i=j;if(context=="start_servers")bad=1;continue}
        j=f_startup_instance_case(i,n,context)
        if(j) {i=j;case_end=f_case_end_line;flow_depth++;continue}
        if(s==";;" && context!="" && case_end>i) {f_startup_statement("case_separator","",i,context);continue}
        if(f_startup_readonly_observation(s,i,context)) {if(context=="start_servers")bad=1;continue}
        # Preserve supported inline branch bodies; an else changes reachability.
        if(s ~ /^(then|else)[[:space:]]+(return[[:space:]]+[0-9]+|\$Logmsg[[:space:]]+"\$[A-Za-z_][A-Za-z0-9_]*")/) {
            if(s ~ /^else[[:space:]]/)f_startup_statement("call_or_control","else",i,context)
            sub(/^(then|else)[[:space:]]+/,"",s)
        }
        if(f_startup_enumeration(s,i,context)) {if(context=="start_servers")bad=1;continue}
        if(f_startup_list_assignment(s,i,context)) {if(context=="start_servers")bad=1;continue}
        if(s ~ /^(\.|source)[[:space:]]/) {
            rhs=s;sub(/^(\.|source)[[:space:]]+/,"",rhs)
            if(f_shell_rhs(rhs) && f_startup_expression(f_shell_value) && f_shell_value ~ /^(\/|\$)/) {
                name=s;sub(/[[:space:]].*/,"",name)
                f_startup_statement("source_reference",name " " f_shell_literal_source,i,context,",\"path_expression\":" jquote(f_shell_value) ",\"source_executed\":false")
            }
            else f_omitted++
            if(context=="start_servers")bad=1
            continue
        }
        if(s=="su \"$SERVERUSER\" -c \"$0 $1\"") {
            f_startup_statement("controller_identity_switch",s,i,context,",\"account_expression\":\"$SERVERUSER\",\"scope\":\"controller_intent_only\",\"effective_child_identity_verified\":false")
            if(context=="start_servers")bad=1
            continue
        }
        if(s ~ /^(return|exit|exec|break|continue)([[:space:];]|$)/) {
            name=s;sub(/[[:space:];].*/,"",name)
            value=s;sub(/^[A-Za-z]+[[:space:]]*/,"",value);sub(/;?[[:space:]]*#.*/,"",value);sub(/;$/,"",value);value=f_trim(value)
            f_startup_statement("flow_termination",name,i,context,",\"exit_status\":" (value ~ /^[0-9]+$/?value:"null") ",\"loop_levels\":" (name ~ /^(break|continue)$/?(value==""?1:(value ~ /^[1-9][0-9]*$/?value:"null")):"null"))
            if(context=="start_servers") {start_returned=1;if(name!="return" || s !~ /^return 0;?$/)bad=1}
            continue
        }
        if(s=="echo \"$*\"" || f_startup_output_only(s)) {f_startup_statement("output_only","",i,context);continue}
        if(s==":" || s==":;") {f_startup_statement("no_op","",i,context);continue}
        if(s ~ /^(unset|read)[[:space:]]+[A-Za-z_][A-Za-z0-9_]*;?$/) {
            name=s;sub(/^[A-Za-z]+[[:space:]]+/,"",name);sub(/;$/, "",name)
            f_startup_statement("selection_mutation","",i,context,",\"variable\":" jquote(name))
            if(context=="start_servers" || context=="")bad=1
            continue
        }
        if(s ~ /^(unset|read|alias|trap|set)([[:space:]]|$)/) {
            f_startup_statement("projection_gap","",i,context,",\"reason\":\"unsupported_shell_selection_effect\"")
            bad=1;continue
        }
        if(s ~ /^\$Logmsg[[:space:]]+"\$[A-Za-z_][A-Za-z0-9_]*";?$/) {
            f_startup_statement("output_helper_call","",i,context,",\"target_expression\":\"$Logmsg\"");continue
        }
        if(s ~ /^(export[[:space:]]+)?[A-Za-z_][A-Za-z0-9_]*=/) {
            rhs=s;sub(/^export[[:space:]]+/,"",rhs);k=rhs;sub(/=.*/,"",k);rhs=substr(rhs,length(k)+2)
            f_startup_command_binding(k,rhs,i,context,"",0)
            if((k=="SHOSTNAMEUNX" && rhs=="`hostname`") || (k=="SHOSTNAMEZOS" && rhs=="`uname -n`")) {
                f_startup_statement("pid_hostname_binding","",i,context,",\"name\":" jquote(k) ",\"transform\":\"kernel_hostname_v1\",\"unconditional\":" ((context==""?global_control:flow_depth)==0?"true":"false") ",\"runtime_executed\":false")
                f_startup_statement("nonselection_assignment","",i,context,",\"variable\":" jquote(k))
                continue
            }
            if(k=="SCRIPT_TIME" && rhs=="`date +%Y%m%d%H%M%S`") {
                f_startup_statement("runtime_timestamp_assignment","",i,context,",\"variable\":\"SCRIPT_TIME\",\"runtime_executed\":false")
                if(context=="start_servers")bad=1
                continue
            }
            if(k=="SHOSTNAME" && rhs ~ /^`hostname \| awk -F[.] '\{ printf \$1 \}'[[:space:]]*`$/) {
                f_startup_statement("nonselection_assignment","",i,context,",\"variable\":\"SHOSTNAME\"")
                if(context=="start_servers")bad=1
                continue
            }
            if((k=="SHOSTNAMEUNX" && rhs=="`hostname`") || (k=="SHOSTNAMEZOS" && rhs=="`uname -n`")) {
                f_startup_statement("nonselection_assignment","",i,context,",\"variable\":" jquote(k))
                continue
            }
            if(f_startup_variable(k) &&
                !((index(rhs,"'") && index(rhs,"$")) || rhs ~ /\\\$/) &&
                f_shell_rhs(rhs) && f_shell_value!="" && f_startup_expression(f_shell_value)) {
                value=f_shell_value
                if ((k ~ /CMD$/ && k !~ /^(STARTCMD|STOPCMD|RESTARTCMD|STATUSCMD)$/ && value !~ /\// && value !~ /[.]sh$/ && value !~ /^\$/) ||
                    (k ~ /(DIR|_LOGS|MYPATH)$/ && value !~ /^(\/|\$)/) ||
                    (k ~ /^SCRIPT_(PRE|MID)$/ && value !~ /^(YES|NO)$/) ||
                    (k ~ /_CONTEXT$/ && value !~ /^[A-Za-z0-9_.-]+$/) ||
                    (k ~ /^(STARTCMD|STOPCMD|RESTARTCMD|STATUSCMD)$/ && value !~ /^(start|stop|restart|reload|status)$/)) {f_startup_invalid_assignment(s,i,context);f_omitted++;continue}
                # Candidate observations are not effective variable settings.
                # A unique literal declaration may request a metadata probe
                # even inside a helper. Python separately proves its reachability
                # and exact value before that observation can select a branch.
                if(k in f_guard_vars && f_guard_vars[k]!=value)f_guard_conflict[k]=1
                f_guard_vars[k]=value
                if(context=="" && global_control==0) {
                    if(k in f_startup_vars && f_startup_vars[k]!=value)f_startup_conflict[k]=1
                    f_startup_vars[k]=value;f_startup_var_lines[k]=i
                } else f_startup_conflict[k]=1
                f_startup_statement("assignment",k "=" f_shell_literal_source,i,context,",\"variable\":" jquote(k) ",\"expression\":" jquote(value) ",\"unconditional\":" ((context==""?global_control:flow_depth)==0?"true":"false"))
            } else {
                if(f_startup_variable(k)) {
                    f_startup_invalid_assignment(s,i,context)
                    if(!f_startup_safe_assignment(rhs))f_startup_statement("unresolved_effect","",i,context)
                } else if(f_startup_safe_assignment(rhs))
                    f_startup_statement("nonselection_assignment","",i,context,",\"variable\":" jquote(k))
                else {f_startup_invalid_assignment(s,i,context);f_startup_statement("unresolved_effect","",i,context)}
                f_omitted++
            }
            if(context=="start_servers")bad=1
            continue
        }
        if(f_startup_command(s)) {
            f_startup_statement("command_reference",f_startup_path " " f_startup_action,i,context)
            if(context=="start_servers" && depth==1 && !pending) {
                start_count++;f_startup_paths[start_count]=f_startup_path;f_startup_actions[start_count]=f_startup_action;f_startup_lines[start_count]=i
            }
            continue
        }
        if(s ~ /^(if|for|while|until|case)([[:space:]]|$)/) {
            # A supported single-line if closes on the same line. It must not
            # leave the later argument dispatcher inside a fictitious branch.
            if(s !~ /^if[[:space:]].*;[[:space:]]*fi;?$/) {
                if(context=="")global_control++
                else flow_depth++
            }
            if(context=="start_servers")bad=1
            if(!f_startup_instance_loop(s,i,context) && !f_startup_guard(s,i,context)) {
                # Unsupported conditions retain only their keyword, not args.
                name=s;sub(/[[:space:]].*/,"",name);f_startup_statement("control",name,i,context);f_omitted++
            }
            continue
        }
        if(s ~ /^(fi|done|esac);?$/ || s ~ /^then[[:space:]]+[A-Za-z_][A-Za-z0-9_]*;[[:space:]]*fi;?([[:space:]]+#.*)?$/) {
            if(context=="" && global_control>0)global_control--
            else if(context!="" && flow_depth>0)flow_depth--
            else {projection_bad=1;f_startup_statement("projection_gap","",i,context,",\"reason\":\"unmatched_control_close\"")}
            f_startup_statement("control",s ~ /^then/?"fi":s,i,context);continue
        }
        if(s ~ /^[A-Za-z_][A-Za-z0-9_]*;?$/ || s ~ /^(then|else|do|return 0;?)$/) {
            f_startup_statement("call_or_control",s,i,context)
            if(context=="start_servers" && s !~ /^return 0;?$/)bad=1
            continue
        }
        f_startup_invalid_assignment(s,i,context)
        if(s ~ /^function[[:space:]]/ || s ~ /^[A-Za-z_][A-Za-z0-9_]*[[:space:]]*\(\)/ || s=="}") {projection_bad=1;f_startup_statement("projection_gap","",i,context,",\"reason\":\"unsupported_function_or_block\"")}
        f_startup_statement("unresolved_effect","",i,context)
        f_omitted++;if(context=="start_servers")bad=1
    }
    # Companions need a proven call from the main controller. Never promote
    # independent sas.servers.pre/mid files into main services automatically.
    if(source ~ /\/sas[.]servers$/ && seen_start==1 && closed && invoked && !bad && !external && start_count) {
        for(j=1;j<=start_count;j++) {
            path=f_startup_resolve(f_startup_paths[j]);refs=f_startup_definition_lines
            action=f_startup_resolve(f_startup_actions[j]);if(f_startup_definition_lines!="")refs=(refs) (refs!=""?",":"") f_startup_definition_lines
            if(path !~ /^\// || path ~ /\/\.\.?($|\/)/ || action!="start" || !safe(path)) {f_partial=1;continue}
            if(path ~ /\/sas[.]servers([.](pre|mid))?$/) {f_partial=1;continue}
            obj="{\"script\":" jquote(path) ",\"operands\":\"start\",\"controller\":" jquote(source) ",\"membership\":\"direct_start_servers\",\"definition_lines\":[" refs "],\"runtime_tested\":false}"
            f_emit("sas.startup.services",obj,"recorded_configuration","Direct start_servers invocation; variable definition lines in record",f_startup_lines[j])
        }
    }
    # Selected excerpts are never represented as a complete script or a
    # complete service list, even when direct invocations were established.
    f_partial=1
    f_startup_statement("projection_assessment","",1,"",",\"structural_valid\":" (!projection_bad && context=="" && global_control==0 && global_braces==0 && seen_start==1 && closed && entry==1?"true":"false") ",\"external_source_or_eval\":" (projection_external?"true":"false") ",\"complete\":false,\"condition_evaluated\":false")
    f_emit("sas.startup.assessment","{\"complete\":false,\"reason\":\"selected_startup_statements_only_indirect_or_conditional_flow_requires_review\",\"omitted_lines\":" (f_omitted+0) "}",
           "collection_execution","Startup source coverage; not a service health check",1,"inferred")
    if(!projection_bad && context=="" && global_control==0 && global_braces==0)f_startup_guard_candidates()
}

function f_path_expression(v,    rest,name) {
    if (!safe(v)) return 0
    rest=v
    while (match(rest,/\$\{?[A-Za-z_][A-Za-z0-9_]*\}?/)) {
        if (substr(rest,RSTART,2)=="${" && substr(rest,RSTART+RLENGTH-1,1)!="}") return 0
        name=substr(rest,RSTART,RLENGTH); sub(/^\$\{?/,"",name); sub(/\}$/, "",name)
        if (name !~ /^(OPENSSL_PATH|ODBCHOME|ORACLE_HOME|PATH|LD_LIBRARY_PATH)$/ &&
            !(tolower(source) ~ /\/objectspawner_usermods[.]sh$/ && name ~ /^(CERT_HOME|CERT_LOC|CERT_KEY|CALIST_LOC)$/)) return 0
        rest=substr(rest,1,RSTART-1) "REF" substr(rest,RSTART+RLENGTH)
    }
    return rest ~ /^[A-Za-z0-9_.\/:+-]+$/
}

function f_java_wrapper(    n,i,s,k,v,p,unit,obj) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i])
        if (s ~ /^#include/) { f_shell_omit("", "wrapper_include_not_resolved", i); continue }
        if (s == "" || s ~ /^#/) continue
        p = index(s, "=")
        if (!p) { f_shell_omit("", "unsupported_wrapper_statement", i); continue }
        k = f_trim(substr(s, 1, p - 1)); v = f_unquote(f_trim(substr(s, p + 1))); unit = ""
        if (length(k) > 128) { f_shell_omit("", "wrapper_property_name_limit", i); continue }
        if (!f_literal(v) || v ~ /%[A-Za-z_][A-Za-z0-9_]*%/) { f_shell_omit("", "dynamic_or_sensitive_wrapper_value_omitted", i); continue }
        if (k ~ /^wrapper[.]java[.]additional[.][0-9]+$/) {
            f_shell_dynamic = 0; f_shell_jvm(k, v, i); continue
        }
        if (k ~ /^wrapper[.]java[.](initmemory|maxmemory)$/) {
            if (v !~ /^[0-9]+$/) { f_shell_omit("", "invalid_wrapper_memory_value", i); continue }
            unit = ",\"unit\":\"MB\""
        } else if (k == "wrapper.java.mainclass") {
            if (v !~ /^[A-Za-z_][A-Za-z0-9_.$]*$/) { f_shell_omit("", "unsupported_wrapper_mainclass", i); continue }
        } else if (k ~ /^wrapper[.]java[.](command|classpath[.][0-9]+|library[.]path[.][0-9]+)$/ ||
                   k ~ /^wrapper[.](working[.]dir|logfile|pidfile)$/) {
            if (v !~ /^[A-Za-z0-9_.\/:+* -]+$/) { f_shell_omit("", "unsupported_wrapper_path_value", i); continue }
        } else { f_shell_omit("", "unrecognized_or_sensitive_wrapper_property_omitted", i); continue }
        obj = "{\"key\":" jquote(k) ",\"value\":" jquote(v) ",\"configuration_format\":\"java_service_wrapper\",\"scope\":\"literal_source_not_executed\",\"effective_state_verified\":false" unit "}"
        f_emit("sas.configuration", obj, "literal_source_not_executed", "wrapper property:" k, i)
    }
}

function f_sas(    text,n,i,s,low,k,v,p,q,j,lib,engine) {
    text = f_strip_comments(f_text, 1)
    if (f_comment_incomplete) return
    n = split(text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); low = tolower(s)
        if (low ~ /^%include[[:space:]]/) {
            sub(/^%[Ii][Nn][Cc][Ll][Uu][Dd][Ee][[:space:]]+/, "", s)
            k = "include"
        } else if (low ~ /^libname[[:space:]]/) {
            sub(/^[Ll][Ii][Bb][Nn][Aa][Mm][Ee][[:space:]]+/, "", s)
            p = match(s, /[[:space:]]/); if (!p) continue
            lib = substr(s, 1, p - 1); s = f_trim(substr(s, p))
            if (lib !~ /^[A-Za-z_][A-Za-z0-9_]*$/) continue
            if (tolower(s) ~ /^base[[:space:]]/) sub(/^[Bb][Aa][Ss][Ee][[:space:]]+/, "", s)
            k = "libname"
        } else continue
        q = substr(s, 1, 1)
        if (q != "'" && q != "\"") { f_omitted++; continue }
        v = ""
        for (j = 2; j <= length(s); j++) {
            p = substr(s, j, 1)
            if (p == q) {
                if (substr(s, j + 1, 1) == q) { v = v q; j++; continue }
                break
            }
            v = v p
        }
        if (j > length(s) || f_trim(substr(s, j + 1)) != ";" || !safe(v)) { f_omitted++; continue }
        if (v ~ /[&%]/) { f_partial = 1; continue }
        if (k == "include") f_emit("sas.configuration", "{\"key\":\"include\",\"value\":" jquote(v) ",\"resolution\":\"not_executed\"}", "literal_source_not_executed", "%include literal", i)
        else f_emit("sas.libraries", "{\"libref\":" f_q(lib) ",\"engine\":\"BASE\",\"path\":" jquote(v) ",\"scope\":\"literal_source_not_executed\"}", "literal_source_not_executed", "LIBNAME literal", i)
    }
}

function f_logs(    n,i,s,t,level,occ,sep,count) {
    n = split(f_text, f_lines, "\n"); occ = ""; sep = ""
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); level = ""
        if (s ~ /^\[[0-9]/) sub(/^\[[0-9TtZz +:.,\/-]+\][[:space:]]*/, "", s)
        else if (s ~ /^[0-9]/) sub(/^[0-9TtZz +:.,\/-]+[[:space:]]+/, "", s)
        t = toupper(s)
        if (t ~ /^\[?(ERROR|WARNING|WARN|FATAL)(\]|:|[[:space:]]|$)/) {
            sub(/^\[/, "", t); sub(/[].:[:space:]].*$/, "", t)
            level = t == "WARN" ? "WARNING" : t
            f_log_counts[level]++; count++
            if (count <= f_occurrence_limit) { occ = occ sep "{\"severity\":" jquote(level) ",\"line\":" i "}"; sep = "," }
        }
    }
    if (count > f_occurrence_limit) f_partial = 1
    f_emit("sas.installation_logs", "{\"path\":" f_q(source) ",\"severity_line_counts\":{\"error\":" (f_log_counts["ERROR"] + 0) ",\"warning\":" (f_log_counts["WARNING"] + 0) ",\"fatal\":" (f_log_counts["FATAL"] + 0) "},\"occurrences\":[" occ "],\"occurrence_limit\":" f_occurrence_limit ",\"raw_lines_exported\":false,\"interpretation\":\"Severity tokens at line start or after a numeric timestamp; not installation success or availability\"}", "log_observation", "severity and line numbers only", 1)
    f_emit("sas.log_locations", f_q(source), "log_observation", "source log path", 1)
}

function f_pam(    n,i,s,a,m,c,j,control,module,args,complete,t) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        m = split(s, a, /[[:space:]]+/)
        if (a[1] !~ /^-?(auth|account|password|session)$/ || m < 3) { f_omitted++; continue }
        control=a[2]; j=3
        if (a[2] ~ /^\[/) {
            while (control !~ /\]$/ && j<=m) control=control " " a[j++]
            t=control; sub(/^\[/,"",t); sub(/\]$/,"",t)
            if (control !~ /\]$/ || t !~ /^[A-Za-z0-9_= -]+$/ || !safe(control)) { f_partial=1; f_omitted++; continue }
        } else if (control !~ /^(required|requisite|sufficient|optional|include|substack)$/) { f_partial=1; f_omitted++; continue }
        if (a[2] ~ /^(include|substack)$/) {
            if (m != 3 || a[3] !~ /^[A-Za-z0-9_.-]+$/ || !safe(a[3])) { f_partial = 1; f_omitted++; continue }
            f_emit("security.authentication", "{\"pam_type\":" jquote(a[1]) ",\"control\":" jquote(a[2]) ",\"include_reference\":" jquote(a[3]) ",\"reference_resolved\":false}", "file_configuration", "PAM include/substack reference; not resolved", i)
            continue
        }
        module=a[j++]; args=""; complete=1
        if (!safe(module) || module !~ /(^|\/)pam_[A-Za-z0-9_.-]+\.so$/) { f_omitted++; f_partial=1; continue }
        for (;j<=m;j++) {
            if (a[j] ~ /^#/) break
            if ((a[j] !~ /^(try_first_pass|use_first_pass|forward_pass|isregular|issystem|use_authtok|quiet|debug|silent|nodelay|delay=[0-9]+)$/ &&
                 !(module ~ /(^|\/)pam_faillock[.]so$/ && a[j] ~ /^(preauth|authfail|authsucc)$/)) || !safe(a[j])) { complete=0; f_omitted++; f_partial=1; continue }
            args=(args) (args!=""?" ":"") a[j]
        }
        f_emit("security.authentication", "{\"pam_type\":" jquote(a[1]) ",\"control\":" jquote(control) ",\"module\":" jquote(module) ",\"arguments\":" jquote(args) ",\"arguments_exported\":" (complete?"true":"false") "}", "file_configuration", "PAM rule; allowlisted arguments only", i)
    }
}

# Tokenize only literal configuration fields. Includes, substitution syntax and
# executable expressions are never evaluated. Track quoting where it changes
# PostgreSQL policy semantics (for example the quoted database name "all").
function f_tokens(s, fields,    i,c,q,nextc,token,started,n,closed) {
    f_clear(fields); f_clear(f_token_quoted)
    q = ""; token = ""; started = n = closed = 0
    for (i = 1; i <= length(s); i++) {
        c = substr(s, i, 1)
        if (q != "") {
            if (c == "\\") { f_partial = 1; return 0 }
            if (c == q) {
                if (q == "'" && substr(s, i + 1, 1) == "'") { token = token "'"; i++ }
                else { q = ""; closed = 1 }
            } else token = token c
        } else if (c == "#") break
        else if (c == "'" || c == "\"") {
            if (started) { f_partial = 1; return 0 }
            q = c; started = 1; f_token_quoted[n + 1] = 1
        } else if (c ~ /[[:space:]]/) {
            if (started) { fields[++n] = token; token = ""; started = closed = 0 }
        } else {
            if (closed) { f_partial = 1; return 0 }
            if (c == "\\") { f_partial = 1; return 0 }
            token = token c; started = 1
        }
    }
    if (q != "") { f_partial = 1; return 0 }
    if (started) fields[++n] = token
    return n
}

function f_literal(v) { return safe(v) && v !~ /[[:cntrl:]`$]/ && v !~ /%\{|&[A-Za-z_]/ }
function f_endpoint_url(v) {
    return f_literal(v) && v ~ /^(https?|ajp|balancer|wss?):\/\/[][A-Za-z0-9_.:-]+(\/[A-Za-z0-9_.\/%~+:-]*)?$/ && v !~ /[?#@]/
}

function f_httpd(    n,i,s,a,m,key,low,value,needed,j,obj,endpoint) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        # Apache does not give an inline '#' PostgreSQL comment semantics.
        # Reject it conservatively, including URL fragments, rather than let
        # the shared tokenizer shorten a literal into a different endpoint.
        if (index(s, "#")) { f_partial = 1; f_omitted++; continue }
        # Conditional/container evaluation is outside the collector: records
        # retain their source line and are not declared effective configuration.
        if (s ~ /^</) { f_omitted++; continue }
        m = f_tokens(s, a); if (!m) { f_omitted++; continue }
        key = a[1]; low = tolower(key); needed = 2; endpoint = 0
        if (low ~ /^(proxypass|proxypassreverse)$/) needed = 3
        else if (low !~ /^(listen|servername|serveralias|serverroot|documentroot|errorlog|customlog|loglevel|include|includeoptional|sslengine|sslprotocol|sslciphersuite|sslcertificatefile|sslcacertificatefile|sslcertificatechainfile|sslproxyengine|balancermember)$/) { f_omitted++; continue }
        if (m < needed) { f_partial = 1; f_omitted++; continue }
        value = a[2]
        if (!f_literal(value) || value ~ /^\|/) { f_partial = 1; f_omitted++; continue }
        if (low ~ /^(proxypass|proxypassreverse)$/) {
            if (a[2] !~ /^\// || (a[3] != "!" && !f_endpoint_url(a[3]))) { f_partial = 1; f_omitted++; continue }
            value = a[2] " " a[3]; endpoint = a[3] != "!"
        } else if (low == "balancermember") {
            if (!f_endpoint_url(a[2])) { f_partial = 1; f_omitted++; continue }
            endpoint = 1
        } else if (low == "listen" || low == "servername") {
            if (value !~ /^[][A-Za-z0-9_.:*-]+$/) { f_partial = 1; f_omitted++; continue }
            endpoint = 1
        } else if (low ~ /^(sslprotocol|sslciphersuite|serveralias)$/) {
            for (j = 3; j <= m; j++) {
                if (!f_literal(a[j])) { value = ""; break }
                value = value " " a[j]
            }
            if (value == "") { f_partial = 1; f_omitted++; continue }
            needed = m
        }
        # Options may include credentials; export no option text, even when the
        # first URL is safe. Their omission is visible rather than silent.
        if (m > needed) { f_partial = 1; f_omitted += m - needed }
        obj = "{" f_pair("key", key) "," f_pair("value", value) ",\"scope\":\"literal_directive_not_effective_configuration\",\"trailing_fields_omitted\":" (m > needed ? "true" : "false") "}"
        f_emit("sas.configuration", obj, "file_configuration", "Apache directive:" key, i)
        if (low ~ /^ssl/) f_emit("security.tls", obj, "file_configuration", "Apache directive:" key, i)
        if (low == "listen") f_emit("sas.ports", obj, "recorded_configuration", "Apache directive:" key, i)
        if (low ~ /^(sslcertificatefile|sslcacertificatefile|sslcertificatechainfile)$/) f_cert_reference(a[2])
        if (endpoint) f_component_endpoint("configured_httpd " key "=" value, "Apache directive:" key, i)
    }
}

function f_pg_allowed(k) {
    return k ~ /^(listen_addresses|port|max_connections|superuser_reserved_connections|shared_buffers|work_mem|maintenance_work_mem|effective_cache_size|temp_buffers|max_worker_processes|max_parallel_workers|max_parallel_workers_per_gather|max_files_per_process|max_locks_per_transaction|data_directory|hba_file|ident_file|unix_socket_directories|unix_socket_permissions|ssl|ssl_cert_file|ssl_ca_file|ssl_crl_file|ssl_ciphers|ssl_min_protocol_version|ssl_max_protocol_version|password_encryption|logging_collector|log_destination|log_directory|log_filename|log_rotation_age|log_rotation_size|log_min_messages|log_connections|log_disconnections|include|include_if_exists|include_dir)$/
}

function f_postgresql(    n,i,s,a,m,p,k,v,obj) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        p = match(s, /[[:space:]=]/)
        if (!p) { f_partial = 1; f_omitted++; continue }
        k = tolower(substr(s, 1, p - 1)); v = f_trim(substr(s, p)); sub(/^=[[:space:]]*/, "", v)
        if (!f_pg_allowed(k)) { f_omitted++; continue }
        m = f_tokens(v, a)
        if (m != 1 || !f_literal(a[1])) { f_partial = 1; f_omitted++; continue }
        v = a[1]
        if (k == "port" && (v !~ /^[0-9]+$/ || v + 0 < 1 || v + 0 > 65535)) { f_partial = 1; f_omitted++; continue }
        if (k ~ /^(max_|superuser_reserved_connections)/ && v !~ /^[0-9]+$/) { f_partial = 1; f_omitted++; continue }
        if (k ~ /^(shared_buffers|work_mem|maintenance_work_mem|effective_cache_size|temp_buffers)$/ && v !~ /^[0-9]+([.][0-9]+)?([kKmMgGtT][bB]?)?$/) { f_partial = 1; f_omitted++; continue }
        if (k == "listen_addresses" && v !~ /^[A-Za-z0-9_.*:,[:space:]-]*$/) { f_partial = 1; f_omitted++; continue }
        obj = "{" f_pair("key", k) "," f_pair("value", v) ",\"configuration_format\":\"postgresql\",\"effective_state_verified\":false}"
        f_emit("sas.configuration", obj, "file_configuration", "PostgreSQL parameter:" k, i)
        if (k == "port") f_emit("sas.ports", obj, "recorded_configuration", "PostgreSQL parameter:" k, i)
        if (k ~ /^ssl/) f_emit("security.tls", obj, "file_configuration", "PostgreSQL parameter:" k, i)
        if (k ~ /^include/) f_partial = 1
        if (k ~ /^(port|listen_addresses)$/) f_component_endpoint("configured_postgresql " k "=" v, "PostgreSQL parameter:" k, i)
        if (k ~ /^(ssl_cert_file|ssl_ca_file)$/) f_cert_reference(v)
    }
}

function f_pg_method(v) { return v ~ /^(trust|reject|md5|password|scram-sha-256|gss|sspi|ident|peer|ldap|radius|cert|pam|bsd)$/ }
function f_pg_hba(    n,i,s,a,m,method_pos,address,mask,obj,j,valid) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        m = f_tokens(s, a)
        if (m >= 2 && a[1] ~ /^(include|include_if_exists|include_dir)$/) {
            if (m != 2 || !f_literal(a[2])) { f_partial = 1; f_omitted++; continue }
            f_emit("security.authentication", "{\"format\":\"pg_hba\",\"include_directive\":" jquote(a[1]) ",\"reference\":" f_q(a[2]) ",\"reference_resolved\":false}", "file_configuration", "PostgreSQL HBA include reference", i)
            f_partial = 1; continue
        }
        if (m < 4 || a[1] !~ /^(local|host|hostssl|hostnossl|hostgssenc|hostnogssenc)$/) { f_partial = 1; f_omitted++; continue }
        method_pos = a[1] == "local" ? 4 : 5; address = a[1] == "local" ? "" : a[4]; mask = ""
        if (a[1] != "local" && m >= 6 && !f_pg_method(a[5]) && a[5] ~ /^[0-9a-fA-F:.]+$/) { method_pos = 6; mask = a[5] }
        if (m < method_pos || !f_pg_method(a[method_pos])) { f_partial = 1; f_omitted++; continue }
        valid = 1
        for (j = 2; j < method_pos; j++) if (!f_literal(a[j])) valid = 0
        if (!valid || (address != "" && address !~ /^[A-Za-z0-9_.\/:@-]+$/)) { f_partial = 1; f_omitted++; continue }
        obj = "{\"format\":\"pg_hba\",\"record_type\":" jquote(a[1]) ",\"database\":" f_q(a[2]) ",\"database_quoted\":" (f_token_quoted[2] ? "true" : "false") ",\"user\":" f_q(a[3]) ",\"user_quoted\":" (f_token_quoted[3] ? "true" : "false") ",\"address\":" (address == "" ? "null" : f_q(address)) ",\"netmask\":" (mask == "" ? "null" : f_q(mask)) ",\"auth_method\":" jquote(a[method_pos]) ",\"options_exported\":false,\"options_omitted\":" (m > method_pos ? "true" : "false") ",\"effective_access_verified\":false}"
        f_emit("security.authentication", obj, "file_configuration", "PostgreSQL HBA record", i)
        if (m > method_pos || a[2] ~ /^@/ || a[3] ~ /^@/) { f_partial = 1; f_omitted += m - method_pos }
    }
}

function f_pg_ident(    n,i,s,a,m,obj) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        m = f_tokens(s, a)
        if (m != 3 || !f_literal(a[1]) || !f_literal(a[2]) || !f_literal(a[3]) || a[2] ~ /^\//) { f_partial = 1; f_omitted++; continue }
        obj = "{\"format\":\"pg_ident\",\"map\":" f_q(a[1]) ",\"system_user\":" f_q(a[2]) ",\"database_user\":" f_q(a[3]) ",\"effective_access_verified\":false}"
        f_emit("security.authentication", obj, "file_configuration", "PostgreSQL literal identity map", i)
    }
}

function f_limits(    n,i,s,a,m,obj) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        m = f_tokens(s, a)
        if (m != 4 || a[1] !~ /^[A-Za-z0-9_@*%:.-]+$/ || a[2] !~ /^(soft|hard|-)$/ ||
            a[3] !~ /^(core|data|fsize|memlock|nofile|rss|stack|cpu|nproc|as|maxlogins|maxsyslogins|priority|locks|sigpending|msgqueue|nice|rtprio|rttime)$/ ||
            a[4] !~ /^(-?[0-9]+|unlimited|infinity)$/ || !safe(a[1])) { f_partial = 1; f_omitted++; continue }
        obj = "{\"domain\":" f_q(a[1]) ",\"limit_type\":" jquote(a[2]) ",\"item\":" jquote(a[3]) ",\"value\":" jquote(a[4]) ",\"effective_limit_verified\":false}"
        f_emit("system.resource_limits", obj, "file_configuration", "Linux configured resource limit", i)
    }
}

function f_nsswitch(    n,i,s,p,k,v,a,m,j,obj,order,valid) {
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        p = index(s, ":"); if (!p) { f_partial = 1; f_omitted++; continue }
        k = f_trim(substr(s, 1, p - 1)); v = f_trim(substr(s, p + 1))
        if (k !~ /^(passwd|group|shadow|hosts|netgroup|services)$/) { f_omitted++; continue }
        m = f_tokens(v, a); valid = m > 0; order = ""
        for (j = 1; j <= m; j++) {
            if (a[j] !~ /^[][A-Za-z0-9_!=.-]+$/ || !safe(a[j])) valid = 0
            order = (order) (j > 1 ? " " : "") a[j]
        }
        if (!valid) { f_partial = 1; f_omitted++; continue }
        obj = "{\"format\":\"nsswitch\",\"database\":" jquote(k) ",\"configured_order\":" f_q(order) ",\"resolution_tested\":false}"
        f_emit("security.authentication", obj, "file_configuration", "Linux name-service selection:" k, i)
    }
}

function f_grid(    n,i,s,l,p,k,v,a,ncol,section,header,headers,obj,sep,j) {
    n = split(f_text, f_lines, "\n"); section = ""; header = 0
    for (i = 1; i <= n; i++) {
        s = f_trim(f_lines[i]); if (s == "" || s ~ /^#/) continue
        sub(/[[:space:]]+#.*$/, "", s); l = tolower(s)
        if (l ~ /^begin[[:space:]]+/) { section = s; sub(/^[^[:space:]]+[[:space:]]+/, "", section); header = 0; continue }
        if (l ~ /^end[[:space:]]+/) { section = ""; header = 0; continue }
        p = index(s, "=")
        if (p) {
            k = f_trim(substr(s, 1, p - 1)); v = f_unquote(substr(s, p + 1))
            if (f_allowed(k)) f_setting(k, v, "LSF assignment:" k, i)
            else if (k ~ /^(QUEUE_NAME|HOST_NAME|HOSTS|USERS|PRIORITY|NICE|MAX|JL_U|RUNLIMIT|CPULIMIT|MEMLIMIT|DATALIMIT|STACKLIMIT|PROCLIMIT|SLOTS|RES_REQ|DESCRIPTION|DEFAULT_QUEUE|DEFAULT_HOST_SPEC|MBD_SLEEP_TIME|SBD_SLEEP_TIME)$/ && safe(v))
                f_emit("sas.grid", "{" f_pair("section", section) "," f_pair("key", k) "," f_pair("value", v) "}", "file_configuration", "LSF assignment:" k, i)
            else f_omitted++
            continue
        }
        if (tolower(section) !~ /^(host|hostgroup|hosttype|hostmodel|resource|cluster|queue)$/) { f_omitted++; continue }
        ncol = split(s, a, /[[:space:]]+/)
        if (!header) {
            if (ncol > 20) { f_partial = 1; continue }
            for (j = 1; j <= ncol; j++) if (a[j] !~ /^[A-Z_][A-Z0-9_\/!.-]*$/) break
            if (j <= ncol) { f_partial = 1; continue }
            header = ncol; f_clear(headers)
            for (j = 1; j <= ncol; j++) headers[j] = a[j]
            continue
        }
        if (ncol != header) { f_partial = 1; continue }
        obj = ""; sep = ""
        for (j = 1; j <= ncol; j++) {
            if (!safe(a[j]) || headers[j] ~ /PASSWORD|SECRET|TOKEN|PRE_EXEC|POST_EXEC|JOB_STARTER|LOGIN_SHELL/) { f_omitted++; continue }
            obj = obj sep jquote(headers[j]) ":" jquote(a[j]); sep = ","
        }
        if (obj != "") f_emit("sas.grid", "{" f_pair("section", section) ",\"configured_row\":{" obj "}}", "file_configuration", "LSF table:" section, i)
    }
}

function f_registry_text(    n,i,s,p,k,v) {
    if (index(f_text, "SAS Installed Software And Components") != 1) { f_error = "unrecognized_deployment_registry_header"; return }
    n = split(f_text, f_lines, "\n")
    for (i = 1; i <= n + 1; i++) {
        s = i <= n ? f_lines[i] : "---"
        if (s ~ /^---/) { f_registry_text_emit(); continue }
        p = index(s, ":"); if (!p) continue
        k = f_trim(substr(s, 1, p - 1)); v = f_trim(substr(s, p + 1))
        if (k !~ /^(Host|Product|Version|Display Name|Display Version|Hot Fix Entry|SASHOME|MAINTENANCE)$/ || !safe(v)) { f_omitted++; continue }
        if (k == "SASHOME" || k == "MAINTENANCE") {
            f_emit(k == "SASHOME" ? "sas.paths.home" : "sas.maintenance", jquote(v), "installation_registry", k, i); continue
        }
        if (!f_reg_line) f_reg_line = i
        if (k == "Hot Fix Entry") { f_reg_hot[++f_reg_hot_count] = v; f_reg_hot_line[f_reg_hot_count] = i }
        else f_reg[k] = v
    }
}

function f_registry_text_emit(    obj,i) {
    if (!f_reg_line) return
    obj = "{" f_pair("platform", f_reg["Host"]) "," f_pair("product_id", f_reg["Product"]) "," f_pair("version", f_reg["Version"]) "," f_pair("displayname", f_reg["Display Name"]) "," f_pair("display_version", f_reg["Display Version"]) "}"
    f_emit("sas.products", obj, "installation_registry", "product record; Host denotes SAS platform code", f_reg_line)
    for (i = 1; i <= f_reg_hot_count; i++) f_emit("sas.hotfixes", "{" f_pair("product_id", f_reg["Product"]) "," f_pair("product_version", f_reg["Version"]) "," f_pair("displayname", f_reg_hot[i]) "}", "installation_registry", "Hot Fix Entry", f_reg_hot_line[i])
    f_clear(f_reg); f_clear(f_reg_hot); f_clear(f_reg_hot_line); f_reg_line = 0; f_reg_hot_count = 0
}

function f_date(s,    d,m,y,pos,days) {
    s = toupper(s)
    if (s !~ /^[0-9][0-9]?[A-Z][A-Z][A-Z][0-9][0-9][0-9][0-9]$/) return ""
    y = substr(s, length(s) - 3) + 0; m = substr(s, length(s) - 6, 3); d = substr(s, 1, length(s) - 7) + 0
    pos = index("JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC", m)
    if (!pos || (pos - 1) % 3) return ""
    m = (pos + 2) / 3
    days = m == 2 ? (y % 4 == 0 && (y % 100 != 0 || y % 400 == 0) ? 29 : 28) : (m == 4 || m == 6 || m == 9 || m == 11 ? 30 : 31)
    if (y < 1900 || d < 1 || d > days) return ""
    return sprintf("%04d-%02d-%02d", y, m, d)
}

function f_sid_assignment(text, token, field, quoted, datefield,    upper,pos,offset,chunk,value,i,c,line,pat,original) {
    original = text; upper = toupper(text); offset = 1
    pat = "(^|[^A-Z0-9_])" token "[[:space:]]*=[[:space:]]*"
    while (match(upper, pat)) {
        pos = RSTART + RLENGTH; chunk = substr(text, pos); value = ""
        if (quoted) {
            if (substr(chunk, 1, 1) != "'") { f_partial = 1; break }
            for (i = 2; i <= length(chunk); i++) {
                c = substr(chunk, i, 1)
                if (c == "'") { if (substr(chunk, i + 1, 1) == "'") { value = value "'"; i++; continue }; break }
                if (c == "\n" || c == "\r") break
                value = value c
            }
            if (i > length(chunk) || substr(chunk, i, 1) != "'") { f_partial = 1; break }
        } else { value = chunk; sub(/[^0-9].*$/, "", value) }
        line = (f_sid_base_line ? f_sid_base_line : 1) + f_count_newlines(substr(original, 1, offset + RSTART - 2))
        if (datefield) value = f_date(value)
        if (value != "" && safe(value)) f_sid_store(field, value, line)
        else f_omitted++
        offset += pos - 1; text = substr(text, pos); upper = toupper(text)
    }
}

function f_sid_store(k,v,line) {
    if (k in f_sid_conflicts) return
    if ((k in f_sid_values) && f_sid_values[k] != v) { delete f_sid_values[k]; delete f_sid_lines[k]; f_sid_conflicts[k] = 1; f_partial = 1; return }
    f_sid_values[k] = v; f_sid_lines[k] = line
}

function f_sid(    n,i,s,k,v,p,statement,begin,stream,body,fields,obj,lines,sep,products,productsep,count,expiry,name,datepos,siteblock,start,header) {
    # NAME is scoped to a SITEINFO statement. Other selected assignments are
    # matched as whole identifiers; CPU/MODEL/authorization statements are absent.
    n = split(f_text, f_lines, "\n")
    header = f_text
    for (i = 1; i <= n; i++) {
        s = f_lines[i]
        if (tolower(s) ~ /^[ \t]*\$_filename[ \t]*=[ \t]*tletter[.]txt[ \t\r]*$/) {
            header = ""
            for (p = 1; p < i; p++) header = header f_lines[p] "\n"
            break
        }
        if (toupper(s) ~ /(^|[^A-Z0-9_])SITEINFO[[:space:]]/) {
            statement = s; start = i
            while (index(statement, ";") == 0 && i < n && length(statement) < 8192) statement = statement "\n" f_lines[++i]
            siteblock = statement
            # Preserve absolute line numbers while matching the small statement.
            f_sid_base_line = start
            f_sid_assignment(siteblock, "NAME", "site_name", 1, 0)
            f_sid_assignment(siteblock, "SITE", "site_number", 0, 0)
            f_sid_base_line = 1
        }
        if (tolower(s) ~ /^[[:space:]]*license_prod[[:space:]]*=[[:space:]]*(sas|lsf)[[:space:]]*$/)
            f_sid_store("license_family",toupper(f_trim(substr(s,index(s,"=")+1))),i)
        if (tolower(s) ~ /^[[:space:]]*(order|release)[[:space:]]*=/) {
            p = index(s, "="); k = f_trim(substr(s, 1, p - 1)); v = f_trim(substr(s, p + 1))
            if (v ~ /^[A-Za-z0-9_.-]+$/ && safe(v)) f_sid_store(tolower(k) == "order" ? "order_number" : "sas_version", v, i)
        }
    }
    f_sid_assignment(header, "OSNAME", "platform", 1, 0)
    f_sid_assignment(header, "BIRTHDAY", "birthday", 1, 1)
    f_sid_assignment(header, "EXPIRE", "expiry_date", 1, 1)
    if (!("site_number" in f_sid_values)) { f_error = "no_supported_unambiguous_SID_site_identity"; return }
    products = ""; productsep = ""
    for (i = 1; i <= n; i++) {
        s = f_lines[i]
        if (tolower(s) ~ /^[ \t]*\$_filename[ \t]*=/) { stream = tolower(f_trim(substr(s, index(s, "=") + 1))) == "tletter.txt"; body = 0; continue }
        if (stream && tolower(s) ~ /^[ \t]*\$_stream[ \t]*=/) { body = toupper(s) ~ /=[- \t]*BEGIN[- \t\r]*$/; continue }
        if (!body) continue
        datepos = match(s, /[0-9][0-9]?[A-Za-z][A-Za-z][A-Za-z][0-9][0-9][0-9][0-9][[:space:]]*$/)
        if (datepos < 2 || substr(s,datepos-1,1) !~ /[ \t]/) continue
        expiry = f_date(f_trim(substr(s, datepos))); name = f_trim(substr(s, 1, datepos - 1))
        gsub(/[ \t]+/, " ", name)
        if (expiry == "" || name == "" || !safe(name) || length(name) > 512 ||
            toupper(name) ~ /^(UNUSED OLAP SLOT|AVAILABLE FOR CONDITIONAL SETINIT)$/ ||
            toupper(name) ~ /^(CPU|MODEL|SERIAL|PASSWORD|SETINIT|AUTHORIZATION|FEATURE|INCREMENT|ACTIVATION|INSTALLATION KEY)([[:space:]=:]|$)/) continue
        if (++count > 5000) { f_partial = 1; break }
        products = products productsep "{" f_pair("name", name) "," f_pair("expiry_date", expiry) "," f_pair("site_number", f_sid_values["site_number"]) "," f_pair("platform", f_sid_values["platform"]) ",\"line\":" i ",\"field_lines\":{\"name\":" i ",\"expiry_date\":" i "}}"; productsep = ","
    }
    obj = ""; lines = ""; sep = ""
    for (k in f_sid_values) { obj = obj sep f_pair(k, f_sid_values[k]); lines = lines sep jquote(k) ":" f_sid_lines[k]; sep = "," }
    obj = "{" obj ",\"products\":[" products "],\"field_lines\":{" lines "},\"applied_to_host\":null,\"interpretation\":\"Supplied entitlement; not proof of application or host hardware\"}"
    f_emit("sas.supplied_license", obj, "supplied_license", "SID selected labels and tletter summaries", f_sid_lines["site_number"], f_partial ? "inferred" : "confirmed")
}

function f_xml(validate,    i,n,start,end,c,q,tag,trimmed,closing,selfclose,name,pos,rest,k,v,j,parent,path,roots,tags,textstart,textpart,pi,oldline,doctype,doctype_root) {
    f_clear(f_xnames); f_clear(f_xrawnames); f_clear(f_xkeys); f_clear(f_xpaths); f_clear(f_xcounts); f_clear(f_xlines); f_clear(f_xattrs)
    f_clear(f_xtexts); f_clear(f_appender)
    f_clear(f_xns); f_clear(f_xnested); f_clear(f_environment); f_clear(f_environment_interface)
    f_clear(f_nonfile); f_clear(f_nonfile_index); f_clear(f_nonfile_names); f_clear(f_nonfile_params); f_clear(f_nonfile_param_sources)
    f_clear(f_logging_names); f_clear(f_logging_refs); f_clear(f_logging_refcounts)
    f_clear(f_reference_tags)
    f_reference_invalid = 0; f_reference_shape = 0; f_reference_root = ""
    f_nonfile_count = 0; f_logging_refcount = 0; f_xml_family = ""
    f_xdepth = 0; f_xline = 1; roots = 0; tags = 0; n = length(f_text); i = 1
    while (i <= n) {
        c = substr(f_text, i, 1)
        if (c != "<") {
            end = index(substr(f_text, i), "<")
            textpart = end ? substr(f_text, i, end - 1) : substr(f_text, i)
            if (f_xdepth == 0 && textpart ~ /[^[:space:]]/) { f_error = "XML_text_outside_root"; return }
            f_decode_error = 0; if (index(textpart, "&")) f_entities(textpart)
            if (f_decode_error || index(textpart, "]]>") > 0) { f_error = "XML_unsupported_entity_or_character"; return }
            if (!validate && f_xdepth && (tolower(f_xnames[f_xdepth]) ~ /^(filename|filepattern)$/ ||
                (f_xml_family == "sas_environments" && f_xnames[f_xdepth] == "service-registry")))
                f_xtexts[f_xdepth] = f_xtexts[f_xdepth] textpart
            f_xline += f_count_newlines(textpart)
            i += length(textpart); continue
        }
        start = i; oldline = f_xline
        if (substr(f_text, i, 4) == "<!--") {
            end = index(substr(f_text, i + 4), "-->")
            if (!end) { f_error = "XML_unclosed_comment"; return }
            tag = substr(f_text, i, end + 6); if (substr(tag, 5, length(tag) - 7) ~ /--/) { f_error = "XML_invalid_comment"; return }
            f_xline += f_count_newlines(tag); i += length(tag); continue
        }
        if (substr(f_text, i, 2) == "<!") {
            # Reference classification never exports or executes CDATA. Normal
            # configuration parsing retains its stricter existing contract.
            if (mode == "xml_classification" && f_reference_location != "" &&
                f_xdepth > 0 && f_reference_root ~ /^(Component|Themes|Validation|cache|client-cache)$/ &&
                substr(f_text, i, 9) == "<![CDATA[") {
                end = index(substr(f_text, i + 9), "]]>")
                if (!end) { f_error = "XML_unclosed_CDATA"; return }
                tag = substr(f_text, i, end + 11)
                f_xline += f_count_newlines(tag); i += length(tag); continue
            }
            # Recognize only this common Log4j declaration. It is never loaded;
            # internal subsets, arbitrary URIs and entity definitions are rejected.
            end = index(substr(f_text, i), ">")
            tag = end ? substr(f_text, i, end) : ""
            if (!roots && !doctype && tag ~ /^<!DOCTYPE[[:space:]]+log4j:configuration[[:space:]]+SYSTEM[[:space:]]+("log4j[.]dtd"|'log4j[.]dtd')[[:space:]]*>$/) {
                doctype = 1; doctype_root = "log4j:configuration"; f_xline += f_count_newlines(tag); i += end; continue
            }
            if (mode == "xml_classification" && f_reference_location != "" && !roots && !doctype &&
                !index(tag, "[") && !index(tag, "]") &&
                tag ~ /^<!DOCTYPE[[:space:]]+(Component|Themes|Validation|cache|client-cache)[[:space:]]+(SYSTEM[[:space:]]+("[^"<>]*"|'[^'<>]*')|PUBLIC[[:space:]]+("[^"<>]*"|'[^'<>]*')[[:space:]]+("[^"<>]*"|'[^'<>]*'))[[:space:]]*>$/) {
                doctype = 1; doctype_root = tag
                sub(/^<!DOCTYPE[[:space:]]+/, "", doctype_root); sub(/[[:space:]].*$/, "", doctype_root)
                f_xline += f_count_newlines(tag); i += end; continue
            }
            f_error = "XML_DTD_entities_CDATA_not_supported"; return
        }
        if (substr(f_text, i, 2) == "<?") {
            end = index(substr(f_text, i + 2), "?>")
            if (!end) { f_error = "XML_unclosed_processing_instruction"; return }
            tag = substr(f_text, i, end + 3)
            if (tag !~ /^<\?xml[[:space:]]/ || roots || tag ~ /encoding[[:space:]]*=[[:space:]]*['"][^'"]*[Uu][Tt][Ff]-?16/) { f_error = "XML_unsupported_processing_instruction_or_encoding"; return }
            f_xline += f_count_newlines(tag); i += length(tag); continue
        }
        q = ""
        for (j = i + 1; j <= n; j++) {
            c = substr(f_text, j, 1)
            if (q != "") { if (c == q) q = ""; else if (c == "<") { f_error = "XML_invalid_attribute"; return } }
            else if (c == "'" || c == "\"") q = c
            else if (c == ">") break
        }
        if (j > n) { f_error = "XML_unclosed_tag"; return }
        tag = substr(f_text, i + 1, j - i - 1); i = j + 1
        f_xline += f_count_newlines(tag)
        trimmed = f_trim(tag); closing = substr(trimmed, 1, 1) == "/"; selfclose = substr(trimmed, length(trimmed), 1) == "/"
        if (closing) trimmed = f_trim(substr(trimmed, 2))
        if (selfclose) trimmed = f_trim(substr(trimmed, 1, length(trimmed) - 1))
        pos = match(trimmed, /[[:space:]]/); name = pos ? substr(trimmed, 1, pos - 1) : trimmed; rest = pos ? substr(trimmed, pos) : ""
        if (name !~ /^[A-Za-z_][A-Za-z0-9_.-]*(:[A-Za-z_][A-Za-z0-9_.-]*)?$/) { f_error = "XML_unsupported_name_or_namespace"; return }
        if (closing) {
            if (selfclose || f_trim(rest) != "" || f_xdepth < 1 || f_xrawnames[f_xdepth] != name) { f_error = "XML_unbalanced_tags"; return }
            if (!validate) f_xml_close()
            f_xdepth--; continue
        }
        f_clear(f_xattrs)
        while (f_trim(rest) != "") {
            rest = f_trim(rest)
            pos = match(rest, /^[A-Za-z_][A-Za-z0-9_.:-]*/)
            if (!pos) { f_error = "XML_invalid_attribute_name"; return }
            k = substr(rest, 1, RLENGTH); rest = f_trim(substr(rest, RLENGTH + 1))
            if (k in f_xattrs) { f_error = "XML_duplicate_attribute_or_namespace"; return }
            if (substr(rest, 1, 1) != "=") { f_error = "XML_missing_attribute_equals"; return }
            rest = f_trim(substr(rest, 2)); q = substr(rest, 1, 1)
            if (q != "'" && q != "\"") { f_error = "XML_unquoted_attribute"; return }
            end = index(substr(rest, 2), q)
            if (!end) { f_error = "XML_unclosed_attribute"; return }
            v = substr(rest, 2, end - 1); rest = substr(rest, end + 2)
            gsub(/[\t\r\n]/, " ", v); f_decode_error = 0; v = f_entities(v)
            if (f_decode_error) { f_error = "XML_unsupported_entity_or_character"; return }
            f_xattrs[k] = v
            if (rest != "" && substr(rest, 1, 1) !~ /[[:space:]]/) { f_error = "XML_missing_attribute_separator"; return }
        }
        if (!f_xml_namespace(name)) return
        if (doctype && !f_xdepth && name != doctype_root) { f_error = "XML_doctype_root_mismatch"; return }
        if (++tags > 100000 || f_xdepth >= 64) { f_error = "XML_structure_limit"; return }
        parent = f_xdepth ? f_xpaths[f_xdepth] : ""
        if (!f_xdepth && ++roots > 1) { f_error = "XML_multiple_roots"; return }
        if (f_xdepth) f_xnested[f_xdepth] = 1
        f_xdepth++; f_xrawnames[f_xdepth] = name; f_xnames[f_xdepth] = f_xcanonical; f_xkeys[f_xdepth] = ("name" in f_xattrs) ? f_xattrs["name"] : ""; f_xlines[f_xdepth] = oldline; f_xtexts[f_xdepth] = ""; f_xnested[f_xdepth] = 0
        f_xcounts[parent SUBSEP name]++; f_xpaths[f_xdepth] = parent "/" name "[" f_xcounts[parent SUBSEP name] "]"
        if (mode == "xml_classification") f_xml_reference_observe()
        if (!validate) f_xml_open()
        if (selfclose) { if (!validate) f_xml_close(); f_xdepth-- }
    }
    if (f_xdepth || roots != 1) f_error = "XML_missing_root_or_closing_tag"
}

# Namespace declarations are inert data. Support only the selected schemas and
# root-scoped bindings; reject rebinding rather than stripping a prefix and
# accidentally turning an application definition into a server setting.
function f_xml_namespace(name,    k,p,prefix,local,uri,attr,expanded,declared) {
    if (!f_xdepth) {
        for (k in f_xattrs) if (k == "xmlns" || k ~ /^xmlns:/) {
            prefix = k == "xmlns" ? "" : substr(k, 7)
            if (prefix == "xml" || prefix == "xmlns" || prefix ~ /:/) { f_error = "XML_unsupported_namespace_binding"; return 0 }
            f_xns[prefix] = f_xattrs[k]
        }
    }
    p = index(name, ":"); prefix = p ? substr(name, 1, p - 1) : ""; local = p ? substr(name, p + 1) : name
    if (p && !(prefix in f_xns)) { f_error = "XML_unbound_namespace"; return 0 }
    uri = prefix in f_xns ? f_xns[prefix] : ""
    if (!f_xdepth) {
        if (local == "configuration" && uri ~ /^http:\/\/www[.]sas[.]com\/xml\/logging\/1[.]0\/?$/) f_xml_family = "sas_logging"
        else if (local == "configuration" && uri ~ /^http:\/\/jakarta[.]apache[.]org\/log4j\/?$/) f_xml_family = "log4j"
        else if (local == "environments" && uri == "http://www.sas.com/xml/schema/sas-environments-9.4") f_xml_family = "sas_environments"
        else if (!p && uri == "" && name ~ /^MetadataServerBackup(Configuration|Manifest)$/) f_xml_family = "metadata_backup"
        else if (mode == "xml_classification" && f_reference_location == "geode_documentation" &&
                 local == "cache" && uri ~ /^http:\/\/(schema[.]pivotal[.]io\/gemfire|geode[.]apache[.]org\/schema)\/cache$/) f_xml_family = "reference_cache"
        else if (p || uri != "") { f_error = "XML_unsupported_name_or_namespace"; return 0 }
        for (k in f_xns) {
            declared = f_xns[k]
            if (declared == uri && f_xml_family ~ /^(sas_logging|log4j|sas_environments|reference_cache)$/) continue
            if (declared == "http://www.w3.org/2001/XMLSchema-instance" && f_xml_family ~ /^(metadata_backup|sas_environments|reference_cache)$/ && k != "") continue
            f_error = "XML_unsupported_namespace_binding"; return 0
        }
    } else {
        if ((f_xml_family == "sas_environments" && uri != "http://www.sas.com/xml/schema/sas-environments-9.4") ||
            (f_xml_family == "reference_cache" && uri != f_reference_namespace) ||
            (f_xml_family !~ /^(sas_environments|reference_cache)$/ && (p || uri != ""))) { f_error = "XML_unsupported_namespace_scope"; return 0 }
    }
    f_clear(f_xexpanded_attrs)
    for (k in f_xattrs) {
        if (k == "xmlns" || k ~ /^xmlns:/) {
            if (f_xdepth) { f_error = "XML_unsupported_namespace_scope"; return 0 }
            continue
        }
        p = index(k, ":")
        if (!p) continue
        prefix = substr(k, 1, p - 1); attr = substr(k, p + 1)
        if (f_xdepth || f_xns[prefix] != "http://www.w3.org/2001/XMLSchema-instance" ||
            !((f_xml_family == "metadata_backup" && attr == "noNamespaceSchemaLocation") ||
              (f_xml_family ~ /^(sas_environments|reference_cache)$/ && attr == "schemaLocation"))) { f_error = "XML_unsupported_attribute_namespace"; return 0 }
        expanded = f_xns[prefix] SUBSEP attr
        if (expanded in f_xexpanded_attrs) { f_error = "XML_duplicate_attribute_or_namespace"; return 0 }
        f_xexpanded_attrs[expanded] = 1
    }
    f_xcanonical = !f_xdepth && f_xml_family == "sas_logging" ? "logging:configuration" : !f_xdepth && f_xml_family == "log4j" ? "log4j:configuration" : local
    if (!f_xdepth && f_xml_family == "reference_cache") f_reference_namespace = uri
    return 1
}

# This mode establishes the purpose of a bounded vendor reference document.
# It is not an exclusion decision for explicitly selected/runtime-linked files:
# the caller must preserve those overrides before using expected_reference.
function f_xml_reference_location(    low) {
    if (source !~ /^\// || source ~ /[[:cntrl:]]|(^|\/)\.\.?($|\/)/) return ""
    if (source ~ /\/Web\/WebAppServer\/[^\/]+\/sas_webapps\/[^\/]+[.]war\//) return "deployed_application"
    low = tolower(source)
    if (low ~ /\/web\/(geode|backup\/geode[.][0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-[0-9][0-9][.][0-9][0-9][.][0-9][0-9])\/javadoc\/javadoc-images\/example[23]?-cache[.]xml$/) return "geode_documentation"
    return ""
}

function f_xml_reference_observe(    d,n,allowed) {
    d = f_xdepth; n = f_xnames[d]
    if (d == 1) f_reference_root = n
    f_reference_tags[n]++
    if (f_reference_location == "deployed_application" && f_reference_root == "Component") {
        allowed = "|Component|PropertyDescriptors|Property|Control|TableEditor|Actions|Open|Close|Columns|Column|ChoiceList|Choice|Views|View|PropertyRef|Dialog|Range|Group|SASTable|SubGroup|License|Required|Product|Custom|Option|TableEditCreate|DynamicChoiceList|FileDialog|FileTransfer|SASDateInterval|TimeSelections|TimeSelection|MultiChoice|"
        if (d == 1 && ("type" in f_xattrs) && ("name" in f_xattrs) && ("icon" in f_xattrs) && ("resource" in f_xattrs)) f_reference_shape++
        if (d == 2 && n == "PropertyDescriptors") f_reference_shape++
        if (n == "Property" && !("type" in f_xattrs)) f_reference_invalid = 1
    } else if (f_reference_location == "deployed_application" && f_reference_root == "Themes") {
        allowed = "|Themes|Theme|Styles|StyleSheet|BrowserStyle|Templates|Template|Images|Image|"
        if (d == 2 && n == "Theme" && ("name" in f_xattrs)) f_reference_shape++
    } else if (f_reference_location == "deployed_application" && f_reference_root == "Validation") {
        allowed = "|Validation|Attributes|Name|SASLibrary|ServerComponent|"
        if (n == "Name" && f_xnames[d-1] == "Attributes" && ("ValidationType" in f_xattrs) &&
            ("ValidationValue" in f_xattrs) && ("ErrorMsg" in f_xattrs)) f_reference_shape++
    } else if (f_reference_location == "geode_documentation" && f_reference_root ~ /^(cache|client-cache)$/) {
        allowed = "|cache|client-cache|region|region-attributes|partition-attributes|cache-loader|class-name|eviction-attributes|lru-entry-count|entry-time-to-live|expiration-attributes|entry-idle-time|parameter|string|lru-memory-size|entry|key|value|declarable|pool|locator|cache-transaction-manager|transaction-listener|cache-server|key-constraint|value-constraint|"
    }
    if (allowed == "" || !index(allowed, "|" n "|")) f_reference_invalid = 1
}

function f_xml_reference_result(    family,decision,reason,obj) {
    family = ""; decision = "retain"
    if (!f_error && !f_reference_invalid) {
        if (f_reference_root == "Component" && f_reference_shape >= 2 && (f_reference_tags["Property"] > 0 || f_reference_tags["View"] > 0)) family = "ui_node_definition"
        else if (f_reference_root == "Themes" && f_reference_shape > 0 && f_reference_tags["Images"] > 0 && f_reference_tags["Templates"] > 0 && f_reference_tags["Styles"] > 0) family = "ui_theme_definition"
        else if (f_reference_root == "Validation" && f_reference_shape > 0) family = "deployment_name_validation_definition"
        else if (f_reference_location == "geode_documentation" && f_reference_root ~ /^(cache|client-cache)$/ && f_reference_tags["region"] > 0) family = "geode_documentation_example"
    }
    if (family != "") decision = "expected_reference"
    reason = f_error ? f_error : family != "" ? "reference_schema_validated" : "unclassified_schema_or_location"
    obj = "{" f_pair("decision", decision) "," f_pair("family", family) "," f_pair("reason", reason) ",\"configuration_values_exported\":false,\"external_resources_loaded\":false}"
    emit("collection.file_classification", obj, "confirmed", "collection_execution", "bounded XML reference schema classification; explicit/runtime overrides belong to caller", 1)
}


# Classify only known vendor UI/reference property schemas in their deployed
# locations. Values are syntax-checked but never interpreted, emitted or used to
# infer configuration. Explicit/additional/runtime source precedence is the
# caller's responsibility, exactly as for xml_classification.
function f_nonxml_reference_location(    n,a,name,stem,folder,tail) {
    if (source !~ /^\// || source ~ /[[:cntrl:]]|(^|\/)\.\.?($|\/)/) return ""
    n=split(source,a,"/");name=a[n];folder=a[n-1]
    if (source ~ /\/Web\/WebAppServer\/[^\/]+\/sas_webapps\/sas[.]storedprocess[.]war\/input\/Samples\/[^\/]+\/[^\/]+[.]properties$/) {
        stem=name;sub(/[.]properties$/,"",stem);sub(/_[a-z][a-z](_[A-Z][A-Z])?$/,"",stem)
        if (stem==folder && folder ~ /^(Welcome|stpfreq|stphello|stpmap|stpods[1-4]|stpstst1|stpvars)$/) return "storedprocess_sample"
    }
    if (source ~ /\/Web\/WebAppServer\/[^\/]+\/sas_webapps\/sas[.]svcs[.]logon[.]war\/WEB-INF\/classes\/[^\/]+[.]properties$/) {
        if (name ~ /^messages(_[a-z][a-z](_[A-Z][A-Z])?)?[.]properties$/) return "logon_messages"
        if (name=="cas-theme-default.properties") return "logon_theme"
    }
    if (source ~ /\/Web\/WebAppServer\/[^\/]+\/sas_webapps\/sas[.](bidashboard|eventsgenerationframework)[.]war\/WEB-INF\/localServices_pl_XX[.]properties$/ ||
        source ~ /\/Web\/WebAppServer\/[^\/]+\/sas_webapps\/sas[.]workflow[.]war\/WEB-INF\/local-jps_pl_XX[.]properties$/) return "translation_placeholder"
    if (!match(source,/\/Web\/SASEnvironmentManager\/server-[0-9][^\/]*-EE\/hq-engine\/hq-server\/webapps\/ROOT\//)) return ""
    tail=substr(source,RSTART+RLENGTH)
    if (tail ~ /^sas\/sas(_[a-z][a-z](_[A-Z][A-Z])?)?[.]properties$/) return "em_header"
    if (tail=="js/ext/cmd/sencha.cfg") return "sencha_framework"
    if (tail=="js/.sencha/workspace/sencha.cfg") return "sencha_workspace"
    if (tail=="js/management/.sencha/app/sencha.cfg") return "sencha_application"
    if (tail !~ /^WEB-INF\/classes\/[^\/]+[.]properties$/) return ""
    if (name ~ /^EEApplicationResources(_[a-z][a-z](_[A-Z][A-Z])?)?[.]properties$/) return "em_messages"
    if (name ~ /^ValidationMessages(_[a-z][a-z](_[A-Z][A-Z])?)?[.]properties$/) return "em_validation"
    if (name ~ /^Default(EE(Role|User)|User)DashboardPreferences[.]properties$/) return "em_dashboard"
    if (name ~ /^Default(EE)?UserPreferences[.]properties$/) return "em_preferences"
    if (name=="controlAction.properties") return "em_actions"
    if (name=="hq.properties") return "em_branding"
    if (name=="taglib.properties") return "em_table"
    return ""
}

function f_nonxml_reference_keys(schema,    names,n,a,i) {
    names=""
    if (schema=="logon_messages") names="INVALID_REQUEST INVALID_REQUEST_PROXY INVALID_SERVICE INVALID_TICKET INVALID_TICKET_SPEC addServiceView application.errors.global application.title " \
        "authenticationFailure.AuthenticationException authenticationFailure.UNKNOWN editServiceView error.authentication.credentials.bad " \
        "error.authentication.credentials.unsupported error.invalid.loginticket error.sas.authentication error.sas.authentication.header error.sas.concurrent.login " \
        "error.sas.csrf.adminDocLinkTitle error.sas.csrf.blocked error.sas.csrf.referer error.sas.csrf.target error.sas.fallback error.sas.guest.denied error.sas.problem " \
        "error.sas.problem.sas error.sas.unlicensed manageServiceView management.services.add.button.cancel management.services.add.button.save " \
        "management.services.add.instructions management.services.add.property.attributes management.services.add.property.description " \
        "management.services.add.property.evaluationOrder management.services.add.property.ignoreAttributes management.services.add.property.name " \
        "management.services.add.property.serviceUrl management.services.add.property.serviceUrl.instructions management.services.add.property.status " \
        "management.services.add.property.status.allowedToProxy management.services.add.property.status.anonymousAccess management.services.add.property.status.enabled " \
        "management.services.add.property.status.ssoParticipant management.services.add.property.themeName management.services.link.logout management.services.manage.action.delete " \
        "management.services.manage.action.edit management.services.manage.label.allowedToProxy management.services.manage.label.enabled management.services.manage.label.name " \
        "management.services.manage.label.serviceUrl management.services.manage.label.ssoParticipant management.services.service.warn management.services.status.deleted " \
        "management.services.status.notdeleted management.services.title password.required registeredService.serviceId.exists required.password required.username " \
        "required.username.password sas.about sas.app.timeout sas.app.timeout.info sas.app.timeout.reenter sas.browser.title sas.copyright sas.done sas.guest sas.legal.notices " \
        "sas.logoff sas.logon sas.mfa.googleauth.label.token sas.mfa.googleauth.pagetitle sas.mfa.simple.label.resend sas.mfa.simple.pagetitle sas.page.title sas.product.name " \
        "sas.release sas.return sas.select.option sas.switchuser screen.authentication.gauth.cancel screen.authentication.gauth.confirm.desc " \
        "screen.authentication.gauth.confirm.title screen.authentication.gauth.deletedevice screen.authentication.gauth.invalid screen.authentication.gauth.invalidtoken " \
        "screen.authentication.gauth.key screen.authentication.gauth.name screen.authentication.gauth.qrimage screen.authentication.gauth.reganotherdevice " \
        "screen.authentication.gauth.register screen.authentication.gauth.registerdesc screen.authentication.gauth.scratchcodes screen.authentication.gauth.selanotherdevice " \
        "screen.authentication.gauth.selectdevice screen.authentication.gauth.selecteddevice screen.blocked.header screen.blocked.message screen.confirmation.message " \
        "screen.cookies.error.header screen.cookies.error.message screen.error.page.doesnotexist screen.logout.header screen.logout.publicuser.denied " \
        "screen.logout.publicuser.detail screen.logout.redirect screen.logout.security screen.logout.timeout screen.mfaUnavailable.heading screen.mfaUnavailable.message " \
        "screen.pm.button.cancel screen.pm.button.close screen.pm.button.submit screen.service.error.header screen.service.sso.error.header screen.service.sso.error.message " \
        "screen.ssl.warning.header screen.ssl.warning.message screen.success.header screen.success.security screen.welcome.button.clear screen.welcome.button.confirm " \
        "screen.welcome.button.login screen.welcome.button.print screen.welcome.button.register screen.welcome.instructions screen.welcome.label.mfatoken " \
        "screen.welcome.label.netid screen.welcome.label.password screen.welcome.label.warn screen.welcome.security screen.welcome.welcome username.password.required " \
        "username.required viewStatisticsView"
    if (schema=="em_dashboard") names=".dashContent.alertSummary.groups .dashContent.alertSummary.range .dashContent.autoDiscovery.range .dashContent.charts .dashContent.charts.range " \
        ".dashContent.controlActions.lastCompleted .dashContent.controlActions.mostFrequent .dashContent.controlActions.nextScheduled .dashContent.controlActions.past " \
        ".dashContent.controlActions.useLastCompleted .dashContent.controlActions.useMostFrequent .dashContent.controlActions.useNextScheduled " \
        ".dashContent.criticalalerts.numberOfAlerts .dashContent.criticalalerts.past .dashContent.criticalalerts.priority .dashContent.criticalalerts.resources " \
        ".dashContent.criticalalerts.selectedOrAll .dashContent.problemResources.hours .dashContent.problemResources.range .dashContent.problems.ignoreList " \
        ".dashContent.problems.showIgnored .dashContent.recentlyApproved.expandedPlatforms .dashContent.recentlyApproved.range .dashContent.resourcehealth.availability " \
        ".dashContent.resourcehealth.performance .dashContent.resourcehealth.resources .dashContent.resourcehealth.throughput .dashContent.resourcehealth.utilization " \
        ".dashContent.slideshow.interval .dashContent.slideshow.range .dashContent.slideshow.rotation .dashContent.summaryCounts.application " \
        ".dashContent.summaryCounts.applicationTypes .dashContent.summaryCounts.group.application .dashContent.summaryCounts.group.cgroups .dashContent.summaryCounts.group.cluster " \
        ".dashContent.summaryCounts.group.clusterTypes .dashContent.summaryCounts.group.groups .dashContent.summaryCounts.group.mixed " \
        ".dashContent.summaryCounts.group.plat.server.service .dashContent.summaryCounts.platform .dashContent.summaryCounts.platformTypes .dashContent.summaryCounts.server " \
        ".dashContent.summaryCounts.serverTypes .dashContent.summaryCounts.service .dashContent.summaryCounts.serviceTypes .dashcontent.portal.portlets.first " \
        ".dashcontent.portal.portlets.second"
    if (schema=="em_preferences") names=".dashContent.recent.resources .resource.common.monitor.visibility.favoriteMetrics.application .resource.common.monitor.visibility.favoriteMetrics.group " \
        ".resource.common.monitor.visibility.favoriteMetrics.platform .resource.common.monitor.visibility.favoriteMetrics.server " \
        ".resource.common.monitor.visibility.favoriteMetrics.service .resource.common.monitor.visibility.metricRange .resource.common.monitor.visibility.metricRange.lastN " \
        ".resource.common.monitor.visibility.metricRange.ro .resource.common.monitor.visibility.metricRange.unit .resource.common.monitor.visibility.metricThreshold " \
        ".userPref.recent.resources"
    if (schema=="em_messages") names="admin.home.CurrentPlatformCount admin.home.LicenseExpiration admin.home.LicenseExpiredNotes admin.home.LicenseInfoTab admin.home.LicensePlatformLimit " \
        "admin.home.TypeAlerts admin.user.changePassword.DefaultPassword"
    if (schema=="em_validation") names="admin.settings.email.error.format admin.settings.error.AlertThrottlingEmail admin.settings.error.AlertThrottlingThreshold admin.settings.error.FieldRequired " \
        "admin.settings.error.OBJECTID admin.settings.error.Threshold admin.settings.error.URLformat admin.settings.error.baselineMinset admin.settings.error.ipaddress " \
        "alert.config.address.errors.required alert.config.email.errors.required alert.config.error.parameterValue alert.config.oid.errors.required errors.numeric"
    if (schema=="em_actions") names="ca-analyze ca-configtest ca-gc ca-graceful ca-gracefulstop ca-pause ca-reindex ca-reload ca-reloadapplications ca-removequeue ca-removetopic ca-reset_vm ca-restart " \
        "ca-restart_platform ca-resume ca-run ca-sendtextmessage ca-shutdown ca-start ca-startapplications ca-stop ca-stopapplications ca-vacuum ca-vacuumanalyze"
    if (schema=="em_table") names="basic.htmlNullValue basic.msg.empty_list basic.show.header error.msg.cant_find_bean error.msg.illegal_access_exception error.msg.invalid_bean error.msg.invalid_decorator " \
        "error.msg.invalid_page error.msg.invocation_target_exception error.msg.no_column_tags error.msg.nosuchmethod_exception export.amount export.banner export.banner.sepchar " \
        "export.csv export.csv.include_header export.csv.label export.csv.mimetype export.decorated export.excel export.excel.include_header export.excel.label " \
        "export.excel.mimetype export.xml export.xml.label export.xml.mimetype paging.banner.all_items_found paging.banner.default.page_size paging.banner.first_label " \
        "paging.banner.group_size paging.banner.include_first_last paging.banner.include_previous_next paging.banner.item_name paging.banner.items_name paging.banner.last_label " \
        "paging.banner.next_label paging.banner.no_items_found paging.banner.one_item_found paging.banner.placement paging.banner.prev_label paging.banner.some_items_found " \
        "sort.behavior"

    if (schema=="em_header") names="header.ev1"
    if (schema=="logon_theme") names="logo.file sas.css.file sas.css.file.ie sas.logo.file"
    if (schema=="em_branding") names="applicationTitle helpBaseURL largeLogo largeLogoName smallLogo smallLogoName"
    if (schema=="sencha_framework") names="framework.name framework.version framework.classpath framework.cmd.minver framework.cmd.version"
    if (schema=="sencha_workspace") names="workspace.build.dir ext.dir workspace.cmd.version"
    if (schema=="sencha_application") names="app.name app.framework app.classpath"
    n=split(names,a," ")
    for(i=1;i<=n;i++)if(a[i]!="")f_nref_allowed[a[i]]=1
}

# A deliberately narrow syntax proof. Escaped keys and unknown escapes remain
# retain. Java Properties continuations are joined before this syntax check.
# Unicode escapes are checked as four hex digits but never expanded/exported.
function f_nonxml_reference_value_syntax(value,    i,c,code) {
    for(i=1;i<=length(value);i++) {
        c=substr(value,i,1)
        if(c!="\\")continue
        i++;c=substr(value,i,1)
        if(c=="")return 0
        if(c=="u") {
            code=substr(value,i+1,4)
            if(length(code)!=4 || code ~ /[^0-9A-Fa-f]/)return 0
            i+=4
        } else if(index("\\tnrf:=#! '\"",c)==0)return 0
    }
    return 1
}

function f_nonxml_reference_continues(s,    i,count) {
    count=0
    for(i=length(s);i>0 && substr(s,i,1)=="\\";i--)count++
    return count%2
}

function f_nonxml_reference_shape(schema,    count) {
    count=f_nref_count
    if(schema=="translation_placeholder")return count==0
    if(schema=="storedprocess_sample")return count>0 || source ~ /_en[.]properties$/
    if(schema=="logon_messages")return f_nref_seen["screen.welcome.button.login"] && f_nref_seen["screen.welcome.label.netid"] && f_nref_seen["screen.welcome.label.password"]
    if(schema=="em_messages")return f_nref_seen["admin.home.LicenseInfoTab"] && f_nref_seen["admin.user.changePassword.DefaultPassword"]
    if(schema=="em_validation")return f_nref_seen["errors.numeric"] && f_nref_seen["admin.settings.error.FieldRequired"]
    if(schema=="em_dashboard")return f_nref_seen[".dashContent.autoDiscovery.range"] && f_nref_seen[".dashcontent.portal.portlets.first"] && f_nref_seen[".dashcontent.portal.portlets.second"]
    if(schema=="em_preferences")return f_nref_seen[".resource.common.monitor.visibility.metricRange"] && f_nref_seen[".resource.common.monitor.visibility.metricThreshold"]
    if(schema=="em_actions")return f_nref_seen["ca-start"] && f_nref_seen["ca-stop"]
    if(schema=="em_table")return f_nref_seen["basic.msg.empty_list"] && f_nref_seen["paging.banner.no_items_found"]
    if(schema=="em_branding")return f_nref_seen["applicationTitle"] && f_nref_seen["largeLogo"] && count==6
    if(schema=="em_header")return count==1
    if(schema=="logon_theme")return count==4
    if(schema=="sencha_framework")return count==5
    if(schema ~ /^sencha_/)return count==3
    return 0
}

function f_nonxml_reference_classification(    schema,n,a,i,s,key,value,position,family,reason,obj,pending) {
    schema=f_nonxml_reference_location();family=""
    f_clear(f_nref_allowed);f_clear(f_nref_seen);f_nref_count=0
    if(index(f_text,sprintf("%c",127)))f_error="properties_unsupported_control_byte"
    if(length(f_text)>2097152)f_error="properties_classification_byte_limit"
    if(!f_error && schema!="") {
        f_nonxml_reference_keys(schema)
        n=split(f_text,a,"\n")
        if(n-1>10000)f_error="properties_classification_line_limit"
        # Every input record has a final LF in f_text. The last split item is
        # not a real blank line and must not terminate a dangling continuation.
        for(i=1;i<n && !f_error;i++) {
            s=a[i];sub(/\r$/,"",s)
            # CR-only separators cannot hide a later assignment in a comment.
            if(index(s,"\r")) {f_error="properties_unsupported_line_separator";break}
            if(length(s)>65536) {f_error="properties_physical_line_limit";break}
            sub(/^[ \t]+/,"",s)
            if(pending)value=value s
            else {
                if(s=="" || s ~ /^[#!]/)continue
                # A complete, unescaped key and separator must occur on the
                # first physical line. Continued keys are deliberately retained.
                if(!match(s,/^[.A-Za-z_][A-Za-z0-9_.-]*[ \t]*[:=]/)) {
                    f_error="properties_unsupported_syntax";break
                }
                position=RLENGTH
                key=substr(s,1,position-1);key=f_trim(key)
                value=substr(s,position+1)
                if((key in f_nref_seen) || (schema=="storedprocess_sample" ? key !~ /^s[1-9][0-9]*[.]txt$/ : !(key in f_nref_allowed))) {
                    f_error="properties_unknown_or_duplicate_key";break
                }
            }
            if(length(value)>131072) {f_error="properties_logical_line_limit";break}
            pending=f_nonxml_reference_continues(s)
            if(pending) {value=substr(value,1,length(value)-1);continue}
            if(!f_nonxml_reference_value_syntax(value)) {f_error="properties_unsupported_value_syntax";break}
            f_nref_seen[key]=1;f_nref_count++
        }
        if(pending && !f_error)f_error="properties_unterminated_continuation"
        if(!f_error && f_nonxml_reference_shape(schema)) {
            if(schema=="translation_placeholder" || (schema=="storedprocess_sample" && !f_nref_count))family="empty_translation_placeholder"
            else if(schema=="storedprocess_sample")family="storedprocess_sample_ui_text"
            else if(schema ~ /^sencha_/)family="bundled_ui_build_metadata"
            else if(schema ~ /^(em_dashboard|em_preferences)$/)family="ui_preference_defaults"
            else if(schema ~ /^(logon_theme|em_branding)$/)family="ui_theme_resources"
            else if(schema=="em_table")family="ui_table_display_definition"
            else family="ui_message_bundle"
        }
    }
    reason=f_error ? f_error : family!="" ? "reference_schema_validated" : "unclassified_schema_or_location"
    obj="{" f_pair("decision",family!="" ? "expected_reference" : "retain") "," f_pair("family",family) "," f_pair("reason",reason) ",\"configuration_values_exported\":false,\"external_resources_loaded\":false}"
    emit("collection.file_classification",obj,"confirmed","collection_execution","bounded property reference schema classification; explicit/runtime overrides belong to caller",1)
}

# Backup settings belong to these current policy/manifest files. They are
# neither active repositories nor the deployment-wide vault. Only the direct
# server identity/base attributes are needed to resolve the policy's relative
# destination offline. Historical Backups/File payloads remain unread as paths
# and are never projected as configuration or sources.
function f_xml_backup(    d,n,k,v,type,obj) {
    d = f_xdepth; n = f_xnames[d]
    if (f_xnames[1] == "MetadataServerBackupManifest") {
        if (d == 2 && n == "MetadataServer") type = "manifest_server"
        else return
    }
    else if (d == 2 && n == "MetadataServer") type = "policy_server"
    else if (d == 2 && n == "BackupConfiguration") type = "policy"
    else if (d == 3 && n == "Schedule" && f_xnames[2] == "Schedules") type = "schedule"
    else return
    for (k in f_xattrs) {
        if ((type == "policy" && k !~ /^(BackupLocation|DaysToRetainBackups)$/) ||
            (type == "policy_server" && k != "GUID") ||
            (type == "manifest_server" && k !~ /^(GUID|Pathname|BackupLocation)$/) ||
            (type == "schedule" && k !~ /^(Event|Weekday[1-7])$/)) continue
        v = f_xattrs[k]
        if (!safe(v) || length(v) > 4096 || v ~ /[[:cntrl:]`]|\$\(/ ||
            (k == "GUID" && (length(v) > 128 || v !~ /^[A-Za-z0-9][A-Za-z0-9._{}-]*$/)) ||
            (k == "DaysToRetainBackups" && (v !~ /^[0-9]+$/ || length(v) > 10 || v + 0 > 2147483647)) ||
            (k == "Event" && v !~ /^[A-Za-z][A-Za-z0-9_.-]*$/) ||
            (k ~ /^Weekday/ && (length(v) > 256 || v ~ /[^0-9Rr,;: -]/))) {
            f_omitted++; f_partial = 1; continue
        }
        obj = "{" f_pair("record_type", type) "," f_pair("property", k) "," f_pair("value", v) "," f_pair("configuration_element", f_xpaths[d])
        obj = obj ",\"runtime_verified\":false,\"variables_expanded\":false,\"existence_verified\":false}"
        f_emit("sas.metadata_backup", obj, "file_configuration", f_xpaths[d] "/@" k, f_xlines[d])
    }
}

function f_xml_environment_open(    d,k) {
    d = f_xdepth
    if (d == 2 && f_xnames[d] == "environment") {
        f_clear(f_environment)
        for (k in f_xattrs) if (k ~ /^(name|default|platform-version)$/) {
            if (safe(f_xattrs[k]) && length(f_xattrs[k]) <= 512 && f_xattrs[k] !~ /[[:cntrl:]`]|\$\(/)
                f_environment[k] = f_xattrs[k]
            else { f_omitted++; f_partial = 1 }
        }
    }
    if (d == 3 && f_xnames[2] == "environment" && f_xnames[d] == "service-registry") {
        # The interface is optional. Absence is preserved, not guessed as SOAP.
        delete f_environment_interface[d]
        if ("interface-type" in f_xattrs) {
            if (safe(f_xattrs["interface-type"]) && f_xattrs["interface-type"] ~ /^[A-Za-z][A-Za-z0-9_.-]*$/)
                f_environment_interface[d] = f_xattrs["interface-type"]
            else { f_environment_interface[d] = ""; f_omitted++; f_partial = 1 }
        }
    }
}

function f_xml_environment_close(    d,value,obj,k,field,sep,coords) {
    d = f_xdepth
    if (d != 3 || f_xnames[2] != "environment" || f_xnames[d] != "service-registry") return
    f_decode_error = 0; value = f_entities(f_trim(f_xtexts[d]))
    if (f_decode_error || f_xnested[d] || value !~ /^https?:\/\// || !f_endpoint_url(value) ||
        ((d in f_environment_interface) && f_environment_interface[d] == "")) { f_omitted++; f_partial = 1; return }
    obj = "{\"record_type\":\"service_registry_reference\"," f_pair("service_registry_url", value)
    coords = "\"service_registry_url\":{\"line\":" f_xlines[d] "," f_pair("locator", f_xpaths[d] "/text()") "}"
    for (k in f_environment) {
        field = k == "name" ? "environment_name" : k == "default" ? "environment_default" : "platform_version"
        obj = obj "," f_pair(field, f_environment[k])
        coords = coords "," jquote(field) ":{\"line\":" f_xlines[2] "," f_pair("locator", f_xpaths[2] "/@" k) "}"
    }
    if (d in f_environment_interface) {
        obj = obj "," f_pair("interface_type", f_environment_interface[d])
        coords = coords ",\"interface_type\":{\"line\":" f_xlines[d] "," f_pair("locator", f_xpaths[d] "/@interface-type") "}"
    }
    obj = obj "," f_pair("environment_element", f_xpaths[2]) ",\"field_sources\":{" coords "},\"runtime_verified\":false,\"availability_verified\":false}"
    f_emit("sas.environment_references", obj, "file_configuration", f_xpaths[d] "/text()", f_xlines[d])
}

function f_xml_logging_open(    d,n,name,cls,kind,idx,k,v,owner,ref,obj,field) {
    d = f_xdepth; n = f_xnames[d]
    if (d == 2 && n == "appender") {
        delete f_nonfile_index[d]
        name = f_xattrs["name"]; cls = f_xattrs["class"]
        if (name != "") f_logging_names[name]++
        kind = cls == "UNXFacilityAppender" ? "syslog" : cls == "sLogAppender" ? "sas_session" : cls == "ARMAppender" ? "arm" : ""
        if (kind == "") return
        if (!safe(name) || length(name) > 512 || name !~ /^[A-Za-z_][A-Za-z0-9_.:-]*$/) { f_omitted++; f_partial = 1; return }
        idx = ++f_nonfile_count; f_nonfile_index[d] = idx; f_nonfile_names[name] = idx
        f_nonfile[idx, "name"] = name; f_nonfile[idx, "class"] = cls; f_nonfile[idx, "kind"] = kind
        f_nonfile[idx, "line"] = f_xlines[d]; f_nonfile[idx, "locator"] = f_xpaths[d]
    }
    if (d == 3 && n == "param" && f_xnames[2] == "appender" && (2 in f_nonfile_index)) {
        idx = f_nonfile_index[2]; cls = f_nonfile[idx, "class"]; k = f_xattrs["name"]
        if (!((cls == "UNXFacilityAppender" && k ~ /^(facility|facilitycode)$/) ||
              (cls == "sLogAppender" && k ~ /^(LogName|level)$/) ||
              (cls == "ARMAppender" && k ~ /^(GetTimes|AppName|GroupName)$/))) return
        if (!("value" in f_xattrs)) { f_partial = 1; return }
        v = f_xattrs["value"]
        if (!safe(v) || length(v) > 512 || v ~ /[[:cntrl:]`]|\$\(/) { f_omitted++; f_partial = 1; return }
        if ((idx SUBSEP k) in f_nonfile_params) { f_partial = 1; f_nonfile[idx, "ambiguous_parameters"] = 1; return }
        f_nonfile_params[idx,k] = v
        f_nonfile_param_sources[idx,k] = "{\"line\":" f_xlines[d] "," f_pair("locator", f_xpaths[d] "/@value") "}"
    }
    if (d == 3 && n == "appender-ref" && f_xnames[2] ~ /^(logger|root|appender)$/) {
        ref = f_xattrs["ref"]; owner = f_xnames[2] == "root" ? "root" : f_xkeys[2]
        if (!safe(ref) || !safe(owner) || length(ref) > 512 || length(owner) > 512 || ref == "" || owner == "") { f_omitted++; f_partial = 1; return }
        idx = ++f_logging_refcount
        f_logging_refs[idx,"ref"] = ref; f_logging_refs[idx,"owner"] = owner; f_logging_refs[idx,"type"] = f_xnames[2]
        f_logging_refs[idx,"line"] = f_xlines[d]; f_logging_refs[idx,"locator"] = f_xpaths[d] "/@ref"
        f_logging_refcounts[ref]++
    }
}

function f_xml_logging_close(    i,k,name,obj,params,coords,sep,fields,a,n,j,ref) {
    if (f_xdepth != 1) return
    for (i = 1; i <= f_nonfile_count; i++) {
        name = f_nonfile[i,"name"]
        if (f_logging_names[name] != 1 || f_nonfile[i,"ambiguous_parameters"]) { f_partial = 1; continue }
        params = ""; coords = ""; sep = ""
        n = split("facility facilitycode LogName level GetTimes AppName GroupName", a, " ")
        for (j = 1; j <= n; j++) {
            k = a[j]; if (!((i SUBSEP k) in f_nonfile_params)) continue
            params = params sep f_pair(k, f_nonfile_params[i,k])
            coords = coords sep jquote(k) ":" f_nonfile_param_sources[i,k]; sep = ","
        }
        obj = "{\"record_type\":\"non_file_appender\"," f_pair("appender", name) "," f_pair("class", f_nonfile[i,"class"]) "," f_pair("destination_kind", f_nonfile[i,"kind"])
        obj = obj ",\"parameters\":{" params "},\"parameter_sources\":{" coords "},\"reference_count\":" (f_logging_refcounts[name] + 0) ",\"runtime_verified\":false}"
        f_emit("sas.logging.appenders", obj, "file_configuration", f_nonfile[i,"locator"], f_nonfile[i,"line"])
    }
    for (i = 1; i <= f_logging_refcount; i++) {
        ref = f_logging_refs[i,"ref"]
        if (!(ref in f_nonfile_names) || f_logging_names[ref] != 1 || f_nonfile[f_nonfile_names[ref],"ambiguous_parameters"]) continue
        obj = "{\"record_type\":\"appender_reference\"," f_pair("owner_type", f_logging_refs[i,"type"]) "," f_pair("owner", f_logging_refs[i,"owner"]) "," f_pair("target_appender", ref) ",\"runtime_verified\":false}"
        f_emit("sas.logging.references", obj, "file_configuration", f_logging_refs[i,"locator"], f_logging_refs[i,"line"])
    }
}

# Private discovery hints use the same validated XML as the exported facts.
function f_order_id(v) { return length(v)<=64 && v ~ /^[A-Za-z0-9][A-Za-z0-9_-]*$/ && safe(v) }
function f_wizard_paths(    a,n,i,s,k) {
    n=split(f_text,a,"\n")
    for(i=1;i<=n;i++) {
        s=f_trim(a[i])
        if (s ~ /^<entry[[:space:]]+key="(LastSSDDir|LastSidFile)"[[:space:]]+value="[^"]+"[[:space:]]*\/>$/) {
            sub(/^.*key="/,"",s); k=s; sub(/".*$/,"",k); sub(/^.*value="/,"",s); sub(/".*$/,"",s)
        } else if (match(s,/(^|[[:space:]-])(LastSSDDir|LastSidFile|[sS]tartup[lL]ocation)([[:space:]]*[:=][[:space:]]*|[[:space:]]+)/)) {
            k=substr(s,RSTART,RLENGTH); gsub(/[[:space:]:=-]/,"",k)
            s=f_unquote(substr(s,RSTART+RLENGTH))
        } else continue
        if (!f_literal(s) || s !~ /^\/[a-zA-Z0-9_. +\/-]+$/ || s ~ /\/[.][.]?\//) continue
        if (resource_index) print tolower(k) "\t" s
        else f_emit("configuration." tolower(k),jquote(s),"recorded_configuration","Wizard path:" k,i)
    }
}
# Only explicit order labels in adjacent table cells. Do not retain HTML,
# links, keys, contact details or infer dates from surrounding document text.
function f_order_summary(    text,n,i,a,label,v,number) {
    text=f_text
    gsub(/[[:space:]]+/," ",text)
    gsub(/<\/[Tt][DdHh][ ]*>/,"\n",text)
    gsub(/<[^>]*>/,"",text)
    n=split(text,a,"\n")
    for(i=1;i<n;i++) {
        label=tolower(f_trim(a[i])); sub(/:$/,"",label)
        if(label ~ /^(sas software |software )?order number$/) {
            v=f_trim(a[i+1])
            if(!f_order_id(v) || (number!="" && number!=v)) return
            number=v
        }
    }
    if(!f_order_id(number) || number!=ENVIRON["S94_EXPECTED_ORDER"]) return
    f_emit("order.number",jquote(number),"software_order","Order Number table cell",0)
    for(i=1;i<n;i++) {
        label=tolower(f_trim(a[i])); sub(/:$/,"",label); v=f_trim(a[i+1])
        if(!safe(v) || v=="" || v ~ /[<>&]|[Kk]ey[ :]/ || length(v)>256) continue
        if(label ~ /^order description:?$/) f_emit("order.description.v",jquote(v),"software_order","Order Description table cell",0)
        if(label ~ /^order date:?$/ && v ~ /^[A-Za-z0-9, .\/-]+$/) f_emit("order.date",jquote(v),"software_order","Order Date table cell",0)
    }
}

function f_xml_open(    d,n,k,v,path,obj,fields,i,a,field,sep,key,component,value_attribute,has_value,endpoint,endpoint_sep,logging_owner) {
    d = f_xdepth; n = f_xnames[d]; path = f_xpaths[d]
    if (mode=="commercial" && f_xnames[1] !~ /^(order|order_ext)$/) return
    if (f_xnames[1]=="ConfigStatus" && source ~ /\/ConfigData\/status[.]xml$/) {
        v=f_xattrs["order"]
        if(n=="ConfiguredObject" && f_order_id(v)) {
            if(resource_index) print "order\t" v
            else if(!f_status_seen[v]++) f_emit("inventory.configured_order",jquote(v),"file_configuration",path "/@order",f_xlines[d])
        }
        return
    }
    if(resource_index && f_xnames[1]=="Metadata" && f_xnames[2]=="Group") {
        if(d==4 && f_xnames[3]=="Members" && n ~ /^(Machine|SoftwareComponent)$/ && f_xattrs["Id"]!="") print "plan\tvalid"
        if(d==4 && f_xnames[3]=="Properties" && n=="Property" && f_xattrs["Name"]=="OrderNumber" && f_order_id(f_xattrs["DefaultValue"]))
            print "plan_order\t" f_xattrs["DefaultValue"]
        return
    }
    if (f_xml_family == "metadata_backup") { f_xml_backup(); return }
    if (f_xml_family == "sas_environments") { f_xml_environment_open(); return }
    if (f_xml_family == "sas_logging") f_xml_logging_open()
    if (f_xnames[1] == "order" || f_xnames[1] == "order_ext") {
        if(d==1) {
            v=f_xattrs["number"]
            if(mode=="commercial" && (!f_order_id(v) || v!=ENVIRON["S94_EXPECTED_ORDER"])) { f_wrong_order=1; return }
            if(f_order_id(v) && resource_index) print "media\t" v
            if(f_xattrs["order_date"] ~ /^[A-Za-z0-9, .\/-]+$/ && length(f_xattrs["order_date"])<40)
                f_emit("order.date",jquote(f_xattrs["order_date"]),"software_order",path "/@order_date",f_xlines[d])
        }
        if(f_wrong_order) return
        # An explicit allowlist prevents a depot order from exporting keys or
        # arbitrary installation data. Order Date precedence belongs to the backend.
        fields = ""
        if (d == 1) fields = "number maint_level time mediatype ship_event depot_version"
        else if (d == 2 && n == "description") fields = "v"
        else if (d == 3 && n == "sid" && f_xnames[2] == "sids") fields = "setnumid ver rev fmtype"
        component = split(fields, a, " ")
        for (i = 1; i <= component; i++) {
            k = a[i]; v = f_xattrs[k]
            if (v == "" || !safe(v)) continue
            key = d == 3 ? "sid." k : d == 2 ? "description.v" : k == "maint_level" ? "maintenance" : k == "time" ? "media_timestamp" : k == "mediatype" ? "media_type" : k
            f_emit("order." key, jquote(v), "software_order", path "/@" k, f_xlines[d])
        }
        return
    }
    if (f_xnames[1] == "Registry") {
        if (n == "Key" && d == 6 && f_xkeys[2] == "Machine" && f_xkeys[3] == "INSTALL") {
            f_clear(f_product)
            if (f_order_id(f_xattrs["last_order"])) {
                f_product["last_order"]=f_xattrs["last_order"]
            }
            f_product["platform"] = f_xkeys[4]; f_product["product_id"] = f_xkeys[5]; f_product["version"] = f_xkeys[6]
        }
        if (n == "Key" && d == 8 && f_xkeys[3] == "INSTALL" && f_xkeys[7] == "maintenance") { f_clear(f_maintenance); f_maintenance["sequence"] = f_xkeys[8] }
        if (n != "Value" || f_xkeys[2] != "Machine") return
        if (!("data" in f_xattrs)) { f_partial = 1; return }
        k = f_xattrs["name"]; v = f_xattrs["data"]
        if (!safe(v)) { f_omitted++; return }
        if (resource_index) {
            if(d==7 && f_xkeys[3]=="INSTALL" && k ~ /^(order|last_order|status)$/) f_product[k]=v
            if (d==4 && f_xkeys[3]=="COMMON" && k=="last_order" && f_order_id(v))
                print "order\t" v
            if(d==4 && f_xkeys[3]=="COMMON" && k=="install_user" && v ~ /^[a-zA-Z_][a-zA-Z0-9_.-]*$/) print "installer\t" v
            return
        }
        if (d == 4 && f_xkeys[3] == "COMMON") {
            key = k == "sashome" ? "sas.paths.home" : k == "last_order" ? "sas.order" : k == "install_user" ? "sas.installer_recorded" : ""
            if (key != "") f_emit(key, jquote(v), "installation_registry", path "/@data", f_xlines[d])
        } else if (d == 5 && f_xkeys[3] == "CONFIG" && k == "location") f_emit("sas.paths.config", jquote(v), "installation_registry", path "/@data", f_xlines[d])
        else if (d == 7 && f_xkeys[3] == "INSTALL" && k ~ /^(displayname|location|order|last_order|status|timestamp|logfile)$/) f_product[k] = v
        else if (d == 9 && f_xkeys[3] == "INSTALL" && f_xkeys[7] == "maintenance" && k ~ /^(id|displayname|status)$/) f_maintenance[k] = v
        return
    }
    if (f_xnames[1] == "Metadata" && (f_xnames[2] == "Group" || (d == 2 && n == "Group"))) {
        if (d == 2 && n == "Group" && f_xattrs["Name"] != "") f_emit("sas.plan", "{\"key\":\"plan_name\",\"value\":" f_q(f_xattrs["Name"]) "}", "planned_configuration", path "/@Name", f_xlines[d])
        if (d == 4 && n == "SoftwareComponent" && f_xnames[3] == "Members" && f_xattrs["Id"] != "") {
            obj = "{" f_pair("id", f_xattrs["Id"]) "," f_pair("name", f_xattrs["Name"]) "," f_pair("product_name", f_xattrs["ProductName"]) "," f_pair("product_id", f_xattrs["ProductIdentifier"]) "," f_pair("version", f_xattrs["SoftwareVersion"]) "}"
            f_emit("sas.planned_components", obj, "planned_configuration", path, f_xlines[d])
        }
        if (d == 4 && n == "Machine" && f_xnames[3] == "Members" && f_xattrs["Id"] != "") { f_clear(f_machine); f_clear(f_machine_props); f_machine["id"] = f_xattrs["Id"]; f_machine["name"] = f_xattrs["Name"] }
        if (d == 6 && n == "DeployedComponent" && f_xnames[5] == "DeployedComponents" && f_xattrs["Id"] != "") {
            obj = "{" f_pair("id", f_xattrs["Id"]) "," f_pair("name", f_xattrs["Name"]) "," f_pair("machine_id", f_machine["id"]) "," f_pair("machine_name", f_machine["name"]) "," f_pair("class_identifier", f_xattrs["ClassIdentifier"]) "}"
            f_emit("sas.planned_deployments", obj, "planned_configuration", path, f_xlines[d])
        }
        if (n == "Property") {
            if (!("DefaultValue" in f_xattrs)) return
            k = f_xattrs["Name"]; v = f_xattrs["DefaultValue"]
            if (k !~ /^(CustomerName|OrderNumber|TSSiteNumber|SiteID|SasVersion|MaintLevel|ShipEvent|Purpose|DerivedPurpose|Platform|PlatformName|PhysicalMachineName|PhysicalMachineOS|PhysicalMachineOSVersion|CPUCount|RAM|DiskSpace|HostName|OperatingSystem|OSVersion|MachineName|CPU|Memory|MachineType|Name)$/ || !safe(v)) return
            if (d == 4 && f_xnames[3] == "Properties") f_emit("sas.plan", "{" f_pair("key", k) "," f_pair("value", v) "}", "planned_configuration", path "/@DefaultValue", f_xlines[d])
            if (d == 6 && f_xnames[4] == "Machine" && f_xnames[5] == "Properties") f_machine_props[k] = f_machine_props[k] (f_machine_props[k] == "" ? "" : ",") jquote(v)
        }
        return
    }
    if (d == 6 && f_xnames[1] == "Redirect" && f_xnames[2] == "LogicalServer" &&
        f_xnames[3] == "UsingComponents" && f_xnames[4] == "ServerComponent" &&
        f_xnames[5] == "SourceConnections" && n == "TCPIPConnection") {
        # A Metadata redirect describes a configured target, which can be remote
        # or an alias. Do not make it a machine identity or a local component
        # endpoint sidecar. Credentials and unrelated attributes stay omitted.
        split("HostName Port ApplicationProtocol CommunicationProtocol", a, " ")
        for (i = 1; i <= 4; i++) {
            k = a[i]; if (!(k in f_xattrs)) continue
            v = f_xattrs[k]
            if (!safe(v) || v == "" ||
                (k == "HostName" && (length(v) > 512 || v !~ /^([A-Za-z0-9_.:%-]+|\[[A-Za-z0-9_.:%-]+\])$/)) ||
                (k == "Port" && (v !~ /^[0-9]+$/ || v + 0 < 1 || v + 0 > 65535)) ||
                (k ~ /Protocol$/ && (length(v) > 128 || v !~ /^[A-Za-z][A-Za-z0-9_.\/-]*$/))) {
                f_omitted++; f_partial = 1; continue
            }
            obj = "{" f_pair("key", "metadata.connection." k) "," f_pair("value", v) "}"
            f_emit("sas.configuration", obj, "file_configuration", path "/@" k, f_xlines[d])
            if (k == "Port") f_emit("sas.ports", obj, "recorded_configuration", path "/@" k, f_xlines[d])
        }
        return
    }
    if (d == 2 && f_xnames[1] == "OMAconfig" && n == "RPOSMGR") {
        # Repository-manager storage is not a backup location. Keep a relative
        # configured path literal and never resolve or read the referenced data.
        if ("PATH" in f_xattrs && f_xattrs["PATH"] != "")
            f_setting("repositorymanager.path", f_xattrs["PATH"], path "/@PATH", f_xlines[d])
        return
    }
    k = "name" in f_xattrs ? f_xattrs["name"] : "Name" in f_xattrs ? f_xattrs["Name"] : f_xattrs["PropertyName"]
    has_value = ("value" in f_xattrs || "data" in f_xattrs || "DefaultValue" in f_xattrs)
    value_attribute = "value" in f_xattrs ? "value" : "data" in f_xattrs ? "data" : "DefaultValue"
    v = f_xattrs[value_attribute]
    if (k != "" && has_value) f_setting(k, v, path "/@" value_attribute, f_xlines[d])
    if (n == "Context" && d == 1) {
        # External Tomcat context descriptors may have arbitrary filenames.
        # Only deployment path references are projected; nested Resources,
        # Valves and their credentials are not treated as endpoint evidence.
        split("path docBase", a, " ")
        for (i = 1; i <= 2; i++) if (a[i] in f_xattrs && safe(f_xattrs[a[i]])) {
            obj = "{" f_pair("key", "web.context." a[i]) "," f_pair("value", f_xattrs[a[i]]) ",\"reference_resolved\":false}"
            f_emit("sas.configuration", obj, "file_configuration", path "/@" a[i], f_xlines[d])
        }
    }
    if (n == "Connector") {
        fields = "port protocol address redirectPort scheme secure SSLEnabled sslEnabledProtocols clientAuth certificateFile certificateKeystoreFile"; obj = ""; sep = ""
        split(fields, a, " ")
        for (i = 1; i <= 12; i++) if (a[i] in f_xattrs) { obj = obj sep f_pair(a[i], f_xattrs[a[i]]); sep = "," }
        if (obj != "") f_emit("security.tls", "{" obj "}", "recorded_configuration", path, f_xlines[d])
        if ("certificateFile" in f_xattrs) f_cert_reference(f_xattrs["certificateFile"])
        endpoint = ""; endpoint_sep = ""
        split("port protocol address", a, " ")
        for (i = 1; i <= 3; i++) if (a[i] in f_xattrs && safe(f_xattrs[a[i]]) && f_xattrs[a[i]] !~ /[[:cntrl:]]/) {
            endpoint = endpoint endpoint_sep a[i] "=" f_xattrs[a[i]]; endpoint_sep = ";"
        }
        if (endpoint != "") f_component_endpoint("configured_Connector " endpoint, path, f_xlines[d])
    }
    if (tolower(n) == "appender" || (f_xnames[1] == "Configuration" && n ~ /^(File|RollingFile|RandomAccessFile|RollingRandomAccessFile)$/)) f_appender[d] = f_xattrs["name"]
    logging_owner = d > 1 && tolower(f_xnames[d - 1]) == "appender" ? d - 1 : 0
    if ((f_xnames[1] == "log4j:configuration" || f_xnames[1] == "logging:configuration") && d > 2 && tolower(f_xnames[d - 1]) == "rollingpolicy" && tolower(f_xnames[d - 2]) == "appender") logging_owner = d - 2
    if (logging_owner && tolower(k) ~ /^(file|filename|filenamepattern|filenameprefix|logfile)$/)
        f_log_destination(f_appender[logging_owner], v, k, path "/@" value_attribute, f_xlines[d])
    if (f_xnames[1] == "Configuration" && n ~ /^(File|RollingFile|RandomAccessFile|RollingRandomAccessFile)$/) {
        if ("fileName" in f_xattrs) f_log_destination(f_appender[d], f_xattrs["fileName"], "fileName", path "/@fileName", f_xlines[d])
        if ("filePattern" in f_xattrs) f_log_destination(f_appender[d], f_xattrs["filePattern"], "filePattern", path "/@filePattern", f_xlines[d])
    }
    if (tolower(n) ~ /^(oma|metadataserver|repository|repositorymanager|authentication)$/) {
        for (k in f_xattrs) if (f_allowed(k)) f_setting(k, f_xattrs[k], path "/@" k, f_xlines[d])
    }
}

function f_log_destination(appender, value, field, locator, line,    kind,obj) {
    if (value == "" || !safe(value) || value ~ /`|\$\(/) { f_partial = 1; return }
    kind = tolower(field) ~ /pattern/ ? "rotation_pattern" : "configured_file"
    obj = "{" f_pair("appender", appender) "," f_pair("path", value) "," f_pair("property", field) "," f_pair("record_type", kind) ",\"variables_expanded\":false,\"existence_verified\":false}"
    f_emit("sas.log_locations", obj, "file_configuration", locator, line)
}

function f_xml_close(    d,n,obj,sep,k,props,value) {
    d = f_xdepth; n = f_xnames[d]
    if (resource_index) {
        if(f_xnames[1]=="Registry" && d==6 && n=="Key" && f_xkeys[2]=="Machine" && f_xkeys[3]=="INSTALL" &&
           tolower(f_product["status"]) !~ /^(failed|removed|uninstalled)$/) {
            if(f_order_id(f_product["order"])) print "order\t" f_product["order"]
            if(f_order_id(f_product["last_order"])) print "order\t" f_product["last_order"]
        }
        return
    }
    if (mode=="commercial") return
    if (f_xml_family == "sas_environments") { f_xml_environment_close(); return }
    if (f_xml_family == "metadata_backup") return
    if (f_xml_family == "sas_logging") f_xml_logging_close()
    if (f_xnames[1] == "Configuration" && tolower(n) ~ /^(filename|filepattern)$/ && d > 1 && f_xnames[d - 1] ~ /^(File|RollingFile|RandomAccessFile|RollingRandomAccessFile)$/) {
        f_decode_error = 0; value = f_entities(f_trim(f_xtexts[d]))
        if (f_decode_error) f_partial = 1
        else f_log_destination(f_appender[d - 1], value, n, f_xpaths[d] "/text()", f_xlines[d])
    }
    if (f_xnames[1] == "Registry" && n == "Key" && f_xkeys[3] == "INSTALL") {
        if (d == 8 && f_xkeys[7] == "maintenance") {
            obj = "{" f_pair("product_id", f_product["product_id"]) "," f_pair("product_version", f_product["version"])
            for (k in f_maintenance) obj = obj "," f_pair(k, f_maintenance[k])
            f_emit(tolower(f_maintenance["displayname"]) ~ /^hotfix/ ? "sas.hotfixes" : "sas.maintenance", obj "}", "installation_registry", f_xpaths[d], f_xlines[d])
        } else if (d == 6) {
            obj = ""; sep = ""
            for (k in f_product) { obj = obj sep f_pair(k, f_product[k]); sep = "," }
            f_emit("sas.products", "{" obj "}", "installation_registry", f_xpaths[d], f_xlines[d])
        }
    }
    if (f_xnames[1] == "Metadata" && f_xnames[2] == "Group" && d == 4 && n == "Machine" && f_xnames[3] == "Members" && f_machine["id"] != "") {
        props = ""; sep = ""
        for (k in f_machine_props) { props = props sep jquote(k) ":[" f_machine_props[k] "]"; sep = "," }
        obj = "{" f_pair("id", f_machine["id"]) "," f_pair("name", f_machine["name"]) ",\"properties\":{" props "},\"platform\":[" f_machine_props["Platform"] "],\"purposes\":[" f_machine_props["Purpose"] "]}"
        f_emit("sas.planned_machines", obj, "planned_configuration", f_xpaths[d], f_xlines[d])
        f_clear(f_machine); f_clear(f_machine_props)
    }
}
