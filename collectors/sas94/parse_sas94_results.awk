# POSIX awk adapter for the collector-owned SAS CSV/procedure results.
# Load sas94_json.awk first. Modes: runtime, metadata, endpoints, components,
# runtime_check, metadata_check. The *_check modes emit no data and exit 0/2.
# Input is bounded by the shell; this parser also bounds records and graph joins.
BEGIN {
    rs_check = mode ~ /_check$/
    rs_batch_error = ENVIRON["S94_BATCH_ERROR"] == "yes"
    rs_family = mode ~ /^runtime/ ? "runtime" : "metadata"
    if (mode != "runtime" && mode != "metadata" && mode != "endpoints" && mode != "components" &&
        mode != "runtime_check" && mode != "metadata_check") {
        rs_failed = 1
        exit 2
    }
    rs_expected["runtime-context.csv"] = "timestamp host source key value status"
    rs_expected["runtime-options.csv"] = "timestamp host source key value status"
    rs_expected["runtime-libraries.csv"] = "timestamp host source libref engine path status"
    rs_expected["runtime-status.csv"] = "timestamp host probe source return_code status detail"
    rs_expected["metadata-context.csv"] = "timestamp host source key value status"
    rs_expected["metadata-objects.csv"] = "timestamp host source query_type uri"
    rs_expected["metadata-attributes.csv"] = "timestamp host source query_type uri attribute value return_code status"
    rs_expected["metadata-associations.csv"] = "timestamp host source query_type uri association target_uri"
    rs_expected["metadata-status.csv"] = "timestamp host phase query_type uri probe return_code status detail"
    rs_runtime_required = "runtime_context_and_options assigned_libraries product_status_log_routing product_status licence_status_log_routing licence_status"
    rs_bom = sprintf("%c%c%c", 239, 187, 191)
}

FNR == 1 {
    if (rs_file != "") rs_finish_file()
    rs_file = FILENAME
    source = s94_initial_source != "" ? s94_initial_source : FILENAME
    source_sha = s94_initial_sha
    rs_base = FILENAME
    sub(/^.*\//, "", rs_base)
    rs_buffer = ""
    rs_start = 0
    rs_file_bad = 0
    rs_header_done = 0
    rs_rows = 0
    if (rs_base in rs_seen_files) {
        rs_problem("duplicate_result_file", 1)
        rs_file_bad = 1
    }
    rs_group = FILENAME
    sub(/\/[^\/]*$/, "", rs_group)
    if (rs_first_group == "") rs_first_group = rs_group
    else if (rs_first_group != rs_group) {
        rs_problem("mixed_query_directories", 1)
        rs_file_bad = 1
    }
    rs_seen_files[rs_base] = 1
    if (!s94_original_bytes_safe(FILENAME)) {
        rs_problem("unsafe_original_input_bytes_or_read_failure", 1)
        rs_file_bad = 1
    }
    if (rs_base == "product-status.log" || rs_base == "setinit.log") {
        if (rs_family != "runtime") rs_problem("unexpected_result_file", 1)
    } else if (!(rs_base in rs_expected) || index(rs_base, rs_family "-") != 1) {
        rs_problem("unexpected_result_file", 1)
        rs_file_bad = 1
    }
}

{
    if (s94_helper_failed || rs_file_bad) next
    rs_line = $0
    if (FNR == 1 && substr(rs_line, 1, 3) == rs_bom) rs_line = substr(rs_line, 4)
    sub(/\r$/, "", rs_line)
    if (rs_base == "product-status.log" || rs_base == "setinit.log") {
        rs_log(rs_line, FNR)
        next
    }
    if (rs_buffer == "") {
        rs_start = FNR
        rs_buffer = rs_line
    } else rs_buffer = rs_buffer "\n" rs_line
    if (length(rs_buffer) > 65536) {
        rs_problem("csv_record_limit", rs_start)
        rs_file_bad = 1
        next
    }
    rs_n = rs_csv(rs_buffer, rs_cell)
    if (rs_n == -1) next
    if (rs_n < 0) {
        rs_problem("malformed_csv", rs_start)
        rs_buffer = ""
        next
    }
    if (!rs_header_done) {
        rs_header = ""
        for (rs_i = 1; rs_i <= rs_n; rs_i++)
            rs_header = (rs_header) (rs_i == 1 ? "" : " ") rs_cell[rs_i]
        if (rs_header != rs_expected[rs_base]) {
            rs_problem("unsupported_csv_header", rs_start)
            rs_file_bad = 1
        } else {
            rs_columns = split(rs_header, rs_col, " ")
            rs_header_done = 1
            rs_headers[rs_base] = 1
        }
    } else if (rs_n != rs_columns) rs_problem("csv_column_count", rs_start)
    else {
        rs_rows++
        if (rs_rows > 500000) {
            rs_problem("csv_row_limit", rs_start)
            rs_file_bad = 1
        } else rs_record(rs_n, rs_start)
    }
    rs_buffer = ""
}

END {
    if (s94_helper_failed) exit 2
    if (rs_file != "") rs_finish_file()
    if (rs_check) {
        rs_complete = !rs_failed && !rs_batch_error
        for (rs_name in rs_expected)
            if (index(rs_name, rs_family "-") == 1 && !rs_headers[rs_name]) rs_complete = 0
        if (rs_family == "runtime") {
            rs_n = split(rs_runtime_required, rs_names, " ")
            for (rs_i = 1; rs_i <= rs_n; rs_i++)
                if (!rs_probe_ok[rs_names[rs_i]] || rs_probe_bad[rs_names[rs_i]]) rs_complete = 0
            if (!rs_product_count || !rs_license_count || rs_log_error || !rs_runtime_host)
                rs_complete = 0
        } else if (!rs_meta_summary || !rs_meta_step || rs_meta_bad || !rs_meta_server || !rs_meta_repository)
            rs_complete = 0
        exit (rs_complete ? 0 : 2)
    }
    if (rs_family == "runtime") rs_emit_logs()
    if (mode == "endpoints") rs_emit_endpoints()
    if (mode == "components") rs_emit_components()
    # A caller may retain complete JSON lines after recognized recoverable
    # omissions. Error facts remain explicit, and *_check still returns 2.
    # Do not override awk's own fatal IO/limit exit status with an exit 0.
    if (rs_failed && salvage != 1) exit 2
}

function rs_csv(text, cells,    i,c,state,n,value,k) {
    for (k in cells) delete cells[k]
    n = 1
    state = 0
    value = ""
    for (i = 1; i <= length(text); i++) {
        c = substr(text, i, 1)
        if (state == 2) {
            if (c == "\"") state = 3
            else value = value c
        } else if (state == 3) {
            if (c == "\"") { value = value "\""; state = 2 }
            else if (c == ",") { cells[n++] = value; value = ""; state = 0 }
            else return -2
        } else if (c == ",") { cells[n++] = value; value = ""; state = 0 }
        else if (c == "\"") {
            if (state != 0) return -2
            state = 2
        } else { value = value c; state = 1 }
        if (n > 32) return -2
    }
    if (state == 2) return -1
    cells[n] = value
    return n
}

function rs_problem(reason, line,    previous) {
    rs_failed = 1
    if (rs_check) return
    rs_problem_count++
    if (rs_problem_count > 1001) return
    if (rs_problem_count == 1001) reason = "parser_event_limit"
    previous = host
    host = s94_initial_host
    emit("collection.parser", "{\"parser\":\"sas_results\",\"reason\":" jquote(reason) "}",
         "error", "collection_execution", "result-parser", line)
    host = previous
}

function rs_finish_file() {
    if (rs_buffer != "") rs_problem("incomplete_csv_record", rs_start)
    if (rs_base in rs_expected && !rs_header_done) rs_problem("missing_csv_header", 1)
    if (rs_base == "setinit.log") rs_setinit_eof = 1
}

function rs_trim(text) { sub(/^[[:space:]]+/, "", text); sub(/[[:space:]]+$/, "", text); return text }

function rs_hpmc_url(value,    authority,name,port,path,n,a,i,encoded) {
    if (length(value)>2048 || tolower(value) !~ /^https?:\/\/[a-z0-9][a-z0-9.-]*(:[0-9]+)?(\/[a-z0-9._~%+\/-]*)?$/) return 0
    authority=value;sub(/^[^:]+:\/\//,"",authority);sub(/\/.*$/,"",authority)
    path=value;sub(/^[^:]+:\/\/[^\/]+/,"",path)
    encoded=path;gsub(/%[0-9A-Fa-f][0-9A-Fa-f]/,"",encoded)
    if (index(encoded,"%")) return 0
    name=authority
    if (index(authority,":")) {
        port=authority;sub(/^.*:/,"",port);sub(/:.*$/,"",name)
        if (length(port)>5 || port+0<1 || port+0>65535) return 0
    }
    sub(/[.]$/,"",name)
    if (length(name)>253) return 0
    n=split(name,a,".")
    if (name ~ /^[0-9.]+$/) {
        if (n!=4) return 0
        for(i=1;i<=n;i++) if (a[i]=="" || length(a[i])>3 || a[i]+0>255) return 0
    } else for(i=1;i<=n;i++) {
        if (length(a[i])>63 || a[i] !~ /^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$/) return 0
    }
    return n>0
}

function rs_type_allowed(type) {
    return index(" Machine ServerContext LogicalServer ServerComponent SASClientConnection TCPIPConnection SASLibrary Directory DatabaseSchema DatabaseCatalog IdentityGroup RepositoryBase ServiceType Tree SoftwareComponent DeployedComponent ServiceComponent Property Person AuthenticationDomain ", " " type " ") > 0
}

function rs_attribute_allowed(type, name) {
    if (index(" Id Name PublicType MetadataCreated MetadataUpdated ", " " name " ")) return 1
    if (rs_log_class(name) != "") return type == rs_log_type(name)
    if (name ~ /^ReportProperty:/) return type == "SoftwareComponent" || type == "ServerComponent" || type == "LogicalServer" || type == "ServiceComponent"
    if (type == "DeployedComponent" || type == "ServiceComponent") return name == "ClassIdentifier"
    if (type == "IdentityGroup" && name == "Desc") return 1
    if (type == "Machine") return index(" DNSName HostName OSName MachineArchitecture ", " " name " ") > 0
    if (type == "TCPIPConnection" || type == "SASClientConnection")
        return index(" HostName Port Service RemoteAddress ApplicationProtocol CommunicationProtocol ", " " name " ") > 0
    if (type == "SASLibrary") return index(" Libref Engine IsPreassigned ", " " name " ") > 0
    if (type == "Directory") return index(" DirectoryName IsRelative ", " " name " ") > 0
    if (type == "DatabaseSchema") return name == "SchemaName"
    if (type == "Property") return index(" PropertyName SQLType IsRequired DefaultValue ", " " name " ") > 0
    if (type == "SoftwareComponent") return name == "ClassIdentifier" ||
        (rs_repository_class(name) != "" && name != "RepositoryPath:iomsrv.metadatasrv.backup.dir")
    if (type == "LogicalServer") return name == "ClassIdentifier" || name == "RepositoryPath:iomsrv.metadatasrv.backup.dir"
    if (type == "ServerComponent") return name == "ClassIdentifier"
    return 0
}

function rs_log_class(name) {
    if (name == "LogLocation:services.rmi.console.log.file.name" || name == "LogLocation:services.rmi.log.file.name" || name == "LogLocation:services.rmi.wrapper.log.file.name") return "jps"
    if (name == "LogLocation:txainfretsrv.log.dir") return "txainfretsrv"
    if (name == "LogLocation:webinfpltfm.jes.persistence.log.dir" || name == "LogLocation:iomsrv.httpserver.logs.dir") return "webinfpltfm"
    if (name == "LogLocation:iomsrv.metadatasrv.journal.log.file" || name == "LogLocation:iomsrv.metadatasrv.log.file.name" || name == "LogLocation:iomsrv.metadatasrv.console.log.file.name") return "0217e202-b560-11db-ad91-001083ff6836"
    if (name == "LogLocation:spawner.objectspawnr.log.file.name" || name == "LogLocation:spawner.objectspawnr.console.log.file.name") return "iom spawner"
    if (name == "LogLocation:iomsrv.webinfdsvrc.log.file.name" || name == "LogLocation:iomsrv.webinfdsvrc.console.log.file.name") return "sasinfrastructuredata"
    if (name == "LogLocation:iomsrv.ossrvsched.log.file.name") return "b379c9c1-89e0-4e72-ba43-6a416899b5dd"
    if (name == "LogLocation:iomsrv.workspacpool.log.file.name") return "620963ee-32bf-4128-bf5f-4b0df8ff90eb"
    if (name == "LogLocation:iomsrv.storprocsrv.log.file.name") return "15931e31-667f-11d5-8804-00c04f35ac8c"
    if (name == "LogLocation:iomsrv.workspacesrv.log.file.name") return "440196d4-90f0-11d0-9f41-00a024bb830c"
    return ""
}

function rs_log_type(name) {
    if (name == "LogLocation:services.rmi.console.log.file.name" || name == "LogLocation:services.rmi.log.file.name" || name == "LogLocation:services.rmi.wrapper.log.file.name") return "SoftwareComponent"
    if (name == "LogLocation:txainfretsrv.log.dir") return "SoftwareComponent"
    if (name == "LogLocation:webinfpltfm.jes.persistence.log.dir" || name == "LogLocation:iomsrv.httpserver.logs.dir") return "SoftwareComponent"
    if (name == "LogLocation:iomsrv.metadatasrv.journal.log.file" || name == "LogLocation:iomsrv.metadatasrv.log.file.name" || name == "LogLocation:iomsrv.metadatasrv.console.log.file.name") return "LogicalServer"
    if (name == "LogLocation:spawner.objectspawnr.log.file.name" || name == "LogLocation:spawner.objectspawnr.console.log.file.name") return "ServerComponent"
    if (name == "LogLocation:iomsrv.webinfdsvrc.log.file.name" || name == "LogLocation:iomsrv.webinfdsvrc.console.log.file.name") return "ServerComponent"
    if (name == "LogLocation:iomsrv.ossrvsched.log.file.name") return "LogicalServer"
    if (name == "LogLocation:iomsrv.workspacpool.log.file.name") return "LogicalServer"
    if (name == "LogLocation:iomsrv.storprocsrv.log.file.name") return "LogicalServer"
    if (name == "LogLocation:iomsrv.workspacesrv.log.file.name") return "LogicalServer"
    return ""
}

function rs_repository_class(name) {
    if (tolower(name) ~ /password|passwd|pwd|metapass|secret|token|credential|private.?key/) return ""
    if (name == "RepositoryPath:svrbakupevm.shared.vault.dir") return "svrbakupevm"
    if (name == "RepositoryPath:iomsrv.httpserver.repository.dir") return "webinfpltfm"
    if (name == "RepositoryPath:iomsrv.metadatasrv.backup.dir") return "0217e202-b560-11db-ad91-001083ff6836"
    if (name ~ /^RepositoryPath:bihpgrdc\.autoload\.([A-Za-z0-9_-]+\.)*dir$/) return "bihpgrdc"
    return ""
}

function rs_association_allowed(name) {
    return index(" AssociatedMachine UsingComponents UsedByComponents DependentComponents DependsOnComponents SourceConnections ProviderConnections DescriptiveComponent ImplementedObjects Properties CustomizedProperties ServiceTypes SoftwareTrees InitProcesses DeployedComponents UsingPackages LibraryConnection DataPackages Domain MemberIdentities IdentityGroups ", " " name " ") > 0
}

function rs_report_allowed(name, cls,    key) {
    key=substr(name,16)
    if (tolower(key) ~ /password|passwd|pwd|metapass|secret|token|credential|private.?key/) return 0
    # BEGIN GENERATED GROUP PROJECTION
    if (key ~ /^oma\.(identitygroup\.[A-Za-z0-9_-]+\.group|group\.[A-Za-z0-9_-]+)\.(display\.name|name|description)$/) return 1
    if (cls=="bihpgrdc" && index(" bihpgrdc.data.builder.group bihpgrdc.data.admin.group "," " key " ")) return 1
    if (cls=="bisrvmid" && index(" vacommon.data.admin.group vacommon.va.users.group vacommon.data.builder.group "," " key " ")) return 1
    # END GENERATED GROUP PROJECTION
    # BEGIN GENERATED ACCOUNT PROJECTION
    if (cls=="15931e31-667f-11d5-8804-00c04f35ac8c" && index(" iomsrv.storprocsrv.gensrvusr.login.userid "," " key " ")) return 1
    if (cls=="440196d4-90f0-11d0-9f41-00a024bb830c" && index(" iomsrv.workspacesrv.gensrvusr.login.userid "," " key " ")) return 1
    if (cls=="620963ee-32bf-4128-bf5f-4b0df8ff90eb" && index(" iomsrv.workspacpool.gensrvusr.login.userid "," " key " ")) return 1
    if (cls=="bidbldmid" && index(" bidbldmid.dbms.userid "," " key " ")) return 1
    if (cls=="bisrvmid" && index(" webapp.bisrvmid.dbms.userid "," " key " ")) return 1
    if (cls=="evmkitevp" && index(" evmkitevp.db.userid "," " key " ")) return 1
    if (cls=="flexthemes" && index(" webapp.flexthemes.db.userid "," " key " ")) return 1
    if (cls=="hyperagntc" && index(" hyperagntc.admin.userid hyperagntc.short.admin.userid "," " key " ")) return 1
    if (cls=="sasinfrastructuredata" && index(" aacmndbsvrc.dbms.admin.userid dcmcomdsvrc.admin.userid iomsrv.webinfdsvrc.userid "," " key " ")) return 1
    if (cls=="searchsas" && index(" searchsas.login.userid "," " key " ")) return 1
    if (cls=="vfabrcersvrc" && index(" vfabrcersvrc.response.user "," " key " ")) return 1
    if (cls=="vfabrchyperc" && index(" vfabrchyperc.dbms.admin.userid vfabrchyperc.server.admin.userid vfabrchyperc.server.database.user vfabrchyperc.server.database.userid vfabrchyperc.server.short.admin.userid "," " key " ")) return 1
    if (cls=="webappsrv" && index(" webappsrv.dbms.admin.userid webappsrv.dbms.userid "," " key " ")) return 1
    if (cls=="webinfpltfm" && index(" dbms.biservmid.admin.userid dbms.biservmid.userid "," " key " ")) return 1
    if (cls!="" && (key==cls ".dbms.userid" || key==cls ".db.userid" || key==cls ".dbms.admin.userid" || key==cls ".login.userid" || key=="webapp." cls ".dbms.userid" || key=="webapp." cls ".db.userid" || key=="webapp." cls ".dbms.admin.userid" || key=="webapp." cls ".login.userid")) return 1
    # END GENERATED ACCOUNT PROJECTION
    # BEGIN GENERATED PORT PROJECTION
    if (cls=="" && index(" server.dproserver.host server.dproserver.port "," " key " ")) return 1
    if (cls=="bihpgrdc" && index(" bihpgrdc.autoload.server.port bihpgrdc.lasrserver.host bihpgrdc.lasrserver.port "," " key " ")) return 1
    if (cls=="globalroot" && index(" midtier.multicast.port server.mailsrv.email.is_enabled server.mailsrv.host server.mailsrv.port vfabrcersvrc.host vfabrcersvrc.is_enabled vfabrcersvrc.server.http.port vfabrcersvrc.server.https.port webappsrv.jms.server.host webappsrv.jms.server.jmxport webappsrv.jms.server.port "," " key " ")) return 1
    if (cls=="hyperagntc" && index(" hyperagntc.agent.setup.agentPort "," " key " ")) return 1
    if (cls=="iom spawner" && index(" spawner.objectspawnr.host spawner.objectspawnr.portbank.port1 spawner.objectspawnr.portbank.port2 spawner.objectspawnr.portbank.port3 "," " key " ")) return 1
    if (cls=="jps" && index(" services.rmi.host services.rmi.port "," " key " ")) return 1
    if (cls=="sasinfrastructuredata" && index(" dcmcomdsvrc.host dcmcomdsvrc.port iomsrv.webinfdsvrc.host iomsrv.webinfdsvrc.port server.aacmndbsvrc.host server.aacmndbsvrc.port "," " key " ")) return 1
    if (cls=="txainfretsrv" && index(" txainfretsrv.crawler.admin.port txainfretsrv.index.builder.port txainfretsrv.pipeline.server.admin.port txainfretsrv.pipeline.server.port txainfretsrv.pipeline.server.web.admin.port txainfretsrv.proxy.server.admin.port txainfretsrv.proxy.server.port txainfretsrv.proxy.server.web.admin.port txainfretsrv.qs.server.port txainfretsrv.qs.server.udp.port txainfretsrv.query.server.port txainfretsrv.query.web.server.port txainfretsrv.server.host txainfretsrv.server.port "," " key " ")) return 1
    if (cls=="vfabrchyperc" && index(" vfabrchyperc.dbms.host vfabrchyperc.server.database.server.port vfabrchyperc.server.multicast.port vfabrchyperc.server.webapp.port vfabrchyperc.server.webapp.secure.port "," " key " ")) return 1
    if (cls=="wipschedsvcs" && index(" wipschedsvcs.cache.locator.host wipschedsvcs.cache.locator.port "," " key " ")) return 1
    if (key ~ /^webapp\.[A-Za-z0-9_.-]+\.(port|host|protocol|is_enabled)$/) return 1
    # END GENERATED PORT PROJECTION
    if (cls=="globalroot" && key ~ /^webappsrv\.[A-Za-z0-9_-]+\.server$/) return 1
    if (cls=="webappsrv" && (key ~ /^webappsrv\.server[A-Za-z0-9_-]*\.(name|is_enabled|(http|https)\.port\.actual|protocol\.actual|jmx\.port)$/ ||
        key=="webappsrv.host" || key=="webappsrv.host.actual" || key=="webappsrv.web.dir")) return 1
    if (cls=="levdirroot" && index(" os.localhost.fqdn.host.name config.lev.dir config.lev.web.logs.dir config.lev.logs.dir config.lev.web.common.log_config.dir oma.person.installer.login.userid "," " key " ")) return 1
    if (cls=="svrbakupevm" && index(" svrbakupevm.retention.period.days svrbakupevm.shared.vault.dir svrbakupevm.configobj.version "," " key " ")) return 1
    if (cls=="bihpgrdc" && index(" bihpgrdc.lasrserver.host bihpgrdc.lasrserver.path bihpgrdc.lasrserver.dataserver.type bihpgrdc.lasrserver.dataserver.host bihpgrdc.lasrserver.dataserver.port bihpgrdc.lasrserver.port bihpgrdc.lasrserver.name bihpgrdc.public.lasrserver.name bihpgrdc.hpmc.url bihpgrdc.release.number bihpgrdc.lasrserver.sigfiles.path "," " key " ")) return 1
    if (cls!="" && (key==cls ".software.component.name" || key==cls ".configobj.version")) return 1
    return (cls == "vfabrchyperc" && key == "vfabrchyperc.server.url") ||
           key ~ /^webapp\.[A-Za-z0-9_.-]+\.(legal\.name|software\.component\.name|url|contextroot)$/ ||
           key ~ /^oma\.person\.[A-Za-z0-9_-]+\.login\.userid$/ ||
           key ~ /^oma\.group\.[A-Za-z0-9_-]+\.(display\.name|description)$/
}

function rs_runtime_key_allowed(name) {
    return index(" SYSVLONG4 SYSVER SYSSCP SYSSCPL SYSJOBID SYSPROCESSNAME SASROOT scope timestamp_basis procedure_log_encoding CONFIG AUTOEXEC WORK MEMSIZE SORTSIZE SUMSIZE CPUCOUNT THREADS ENCODING LOCALE TIMEZONE FULLSTIMER ", " " name " ") > 0
}

function rs_record(n, line,    i,column,value,json,key,status,oldhost,valid,uri,attr,combined,propertyname) {
    for (column in rs_row) delete rs_row[column]
    valid = 1
    for (i = 1; i <= n; i++) {
        column = rs_col[i]
        value = rs_cell[i]
        if (!safe(value)) { rs_row[column] = ""; rs_redacted[column] = 1; valid = 0 }
        else { rs_row[column] = value; delete rs_redacted[column] }
    }
    if (!valid) rs_problem("sensitive_or_oversized_cell_omitted", line)
    if (rs_family == "runtime" && rs_row["key"] != "" && !rs_runtime_key_allowed(rs_row["key"])) {
        rs_problem("unsupported_runtime_key", line)
        return
    }
    if (rs_family == "metadata" && rs_row["query_type"] != "" && !rs_type_allowed(rs_row["query_type"])) {
        rs_problem("unsupported_metadata_type", line)
        return
    }
    if (rs_base == "metadata-context.csv" &&
        !index(" METASERVER METAPORT METAREPOSITORY METAPROTOCOL expected_repository visibility timestamp_basis limits extended_identity_scope ", " " rs_row["key"] " ")) {
        rs_problem("unsupported_metadata_context_key", line)
        return
    }
    if (rs_base == "metadata-attributes.csv" && !rs_attribute_allowed(rs_row["query_type"], rs_row["attribute"])) {
        rs_problem("unsupported_metadata_attribute", line)
        return
    }
    if (rs_base == "metadata-associations.csv" && !rs_association_allowed(rs_row["association"])) {
        rs_problem("unsupported_metadata_association", line)
        return
    }
    # Property values remain limited by the supplied program; require the
    # associated allowlisted property name before accepting a DefaultValue.
    if ((rs_row["query_type"] == "SoftwareComponent" || rs_row["query_type"] == "LogicalServer" || rs_row["query_type"] == "ServerComponent" || rs_row["query_type"] == "ServiceComponent") && rs_row["status"] == "ok" && rs_row["return_code"] == "0") {
        if (rs_row["attribute"] == "ClassIdentifier") rs_repository_owner[rs_row["uri"]] = tolower(rs_row["value"])
        if (rs_row["attribute"] ~ /^ReportProperty:/ &&
            (!rs_report_allowed(rs_row["attribute"],rs_repository_owner[rs_row["uri"]]) ||
             (rs_row["value"] == "" && !(rs_row["attribute"] == "ReportProperty:svrbakupevm.shared.vault.dir" &&
               rs_row["query_type"] == "SoftwareComponent" && rs_repository_owner[rs_row["uri"]] == "svrbakupevm")) || rs_row["value"] ~ /[\\$`[:cntrl:]]|^@.*@$/)) {
            rs_problem("invalid_report_property_projection",line)
            return
        }
        if (rs_row["attribute"] ~ /^LogLocation:/ &&
            (rs_log_class(rs_row["attribute"]) != rs_repository_owner[rs_row["uri"]] ||
             rs_row["value"] == "" || rs_row["value"] ~ /[[:cntrl:]`]|\$\(|(^|\/)\.\.(\/|$)/)) {
            rs_problem("invalid_log_projection", line)
            return
        }
        if (rs_row["attribute"] ~ /^RepositoryPath:/ &&
            (rs_repository_class(rs_row["attribute"]) != rs_repository_owner[rs_row["uri"]] ||
             rs_row["value"] !~ /^\// || rs_row["value"] ~ /[\\$@[:cntrl:]]|(^|\/)\.\.(\/|$)/)) {
            rs_problem("invalid_repository_projection", line)
            return
        }
    }
    if (rs_row["query_type"] == "Property" && rs_row["status"] == "ok" && rs_row["return_code"] == "0") {
        if (rs_row["attribute"] == "Name" || rs_row["attribute"] == "PropertyName")
            rs_property[rs_row["uri"]] = rs_row["value"]
        if (rs_row["attribute"] == "DefaultValue") {
            propertyname = tolower(rs_property[rs_row["uri"]])
            gsub(/[_ .-]/, "", propertyname)
            if ((propertyname == "command" || propertyname == "cmdline") &&
                (rs_row["source"] != "METADATA_GETATTR; launch-script projection only; command arguments omitted" ||
                 rs_row["value"] !~ /^\/.*\.sh$/ ||
                 rs_row["value"] ~ /[\\$`;&|<>()\047\042[:cntrl:]]|(^|\/)\.\.(\/|$)|\.sh[[:space:]]/)) {
                rs_problem("invalid_launch_script_projection",line)
                rs_row["value"] = ""
                rs_redacted["value"] = 1
                valid = 0
            }
            if ((propertyname == "smpmode" && rs_row["value"] !~ /^[01]$/) ||
                ((propertyname == "install" || propertyname == "path") &&
                 (rs_row["value"] !~ /^\// || rs_row["value"] ~ /[\\$`[:cntrl:]]|(^|\/)\.\.(\/|$)/))) {
                rs_problem("invalid_lasr_property_value",line)
                rs_row["value"] = ""
                rs_redacted["value"] = 1
                valid = 0
            }
            if (propertyname == "vaahpmcurl" && !rs_hpmc_url(rs_row["value"])) {
                rs_problem("invalid_hpmc_url_property_value",line)
                rs_row["value"] = ""
                rs_redacted["value"] = 1
                valid = 0
            }
            if (!index(" hostname host port tcpport metaport serverport configdir configurationdirectory workingdirectory logdir logext outputdir outdir directory loadbalancing loadbalance command cmdline sasroot sashome sasconfig contextname servertype smpmode install path vaahpmcurl ", " " propertyname " ") ||
                (propertyname=="vaahpmcurl" && tolower(rs_property[rs_row["uri"]])!="vaa.hpmc.url")) {
                rs_problem("unapproved_property_value_omitted", line)
                rs_row["value"] = ""
                rs_redacted["value"] = 1
                valid = 0
            }
        }
    }
    status = "confirmed"
    if (!valid || rs_row["status"] ~ /error|warning|partial|truncat|not_run|not_available|not_found|omitted/)
        status = "not_found"
    if (rs_base == "metadata-attributes.csv" && (rs_row["return_code"] != "0" || rs_row["status"] != "ok")) {
        rs_row["value"] = ""
        rs_redacted["value"] = 1
        status = "not_found"
    }
    if (rs_base == "runtime-context.csv" && rs_row["host"] ~ /^[A-Za-z0-9_.-]+$/) {
        if (rs_runtime_host != "" && rs_runtime_host != rs_row["host"]) {
            rs_runtime_host_conflict = 1
            rs_problem("conflicting_session_host", line)
        }
        else rs_runtime_host = rs_row["host"]
    }
    if (rs_base == "runtime-status.csv") {
        if (rs_row["status"] == "ok" && rs_row["return_code"] == "0") rs_probe_ok[rs_row["probe"]] = 1
        else rs_probe_bad[rs_row["probe"]] = 1
    }
    if (rs_base == "metadata-context.csv" && rs_row["status"] == "ok") {
        if (rs_row["key"] == "METASERVER" && rs_row["value"] != "") rs_meta_server = 1
        if (rs_row["key"] == "METAREPOSITORY" && rs_row["value"] != "") rs_meta_repository = 1
    }
    if (rs_base == "metadata-status.csv") {
        if (rs_row["phase"] == "summary" && rs_row["status"] == "completed_allowlisted_queries_review_rows" && rs_row["return_code"] == "0") rs_meta_summary = 1
        if (rs_row["phase"] == "sas_execution" && rs_row["status"] == "data_step_ok_review_query_status" && rs_row["return_code"] == "0") rs_meta_step = 1
        if (rs_row["status"] ~ /error|warning|partial|truncat|not_run|unexpected/) rs_meta_bad = 1
    }
    if (mode == "endpoints" || mode == "components") rs_graph(line, valid)
    if (rs_check || mode == "endpoints" || mode == "components") return
    json = "{"
    for (i = 1; i <= n; i++) {
        column = rs_col[i]
        json = (json) (i == 1 ? "" : ",") jquote(column) ":" (rs_redacted[column] ? "null" : jquote(rs_row[column]))
    }
    json = json "}"
    key = rs_family == "runtime" ? "sas.runtime" : "sas.metadata"
    oldhost = host
    host = rs_row["host"] ~ /^[A-Za-z0-9_.-]+$/ ? rs_row["host"] : ""
    emit(key, json, status, "sas_session", "CSV row " line, line)
    host = oldhost
}

function rs_log(text, line,    clean,name,value,field,k) {
    if (text ~ /^[[:space:]]*ERROR([[:space:]:]|$)/) rs_log_error = 1
    if (rs_base == "setinit.log" && rs_setinit_products(text, line)) return
    if (!safe(text)) return
    clean = rs_trim(text)
    if (rs_base == "product-status.log") {
        if (clean ~ /^For[[:space:]]+.+[.][.][.]$/) {
            name = clean
            sub(/^For[[:space:]]+/, "", name)
            sub(/[[:space:]]*[.][.][.]$/, "", name)
            if (name == "" || !safe(name)) return
            rs_product_current++
            rs_product_name[rs_product_current] = name
            rs_product_source[rs_product_current] = source
            rs_product_line[rs_product_current] = line
        } else if (rs_product_current && tolower(clean) ~ /^(custom|image) version information:[[:space:]]*[^[:space:]]+$/) {
            field = tolower(clean) ~ /^custom / ? "custom_version" : "image_version"
            value = clean
            sub(/^[^:]+:[[:space:]]*/, "", value)
            k = rs_product_current SUBSEP field
            if (k in rs_product_value && rs_product_value[k] != value) {
                rs_product_conflict[k] = 1
                rs_problem("conflicting_procedure_field", line)
            }
            else {
                if (!(k in rs_product_value)) rs_product_count++
                rs_product_value[k] = value
                rs_product_fieldline[k] = line
            }
        }
    } else if (clean ~ /^[^:]+:/) {
        name = clean
        sub(/:.*/, "", name)
        name = tolower(rs_trim(name))
        field = name == "site name" ? "site_name" : name == "site number" ? "site_number" : \
                name == "expiration" || name == "expiration date" ? "expiry_date" : \
                name == "operating system" ? "platform" : name == "current version" ? "current_version" : ""
        if (field == "") return
        value = clean
        sub(/^[^:]+:[[:space:]]*/, "", value)
        sub(/[.; ]+$/, "", value)
        if ((substr(value,1,1) == "'" && substr(value,length(value),1) == "'") ||
            (substr(value,1,1) == "\"" && substr(value,length(value),1) == "\""))
            value = substr(value,2,length(value)-2)
        if (value == "" || !safe(value)) return
        if (field == "site_number" && value !~ /^[0-9]+$/) return
        if (field == "expiry_date" && value !~ /^[0-9][0-9]?[A-Za-z][A-Za-z][A-Za-z][0-9][0-9][0-9][0-9]$/ &&
            value !~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/) return
        if (field in rs_license && rs_license[field] != value) {
            rs_license_conflict[field] = 1
            rs_problem("conflicting_procedure_field", line)
        }
        else {
            if (!(field in rs_license) && (field == "site_name" || field == "site_number")) rs_license_count++
            rs_license[field] = value
            rs_license_line[field] = line
            rs_license_source = source
            rs_license_sha = source_sha
        }
    }
}

function rs_setinit_problem(reason, line) {
    if (!rs_setinit_bad) rs_problem(reason, line)
    rs_setinit_bad = 1
}

function rs_setinit_date(value,    day,month,year,days) {
    if (value !~ /^[0-9][0-9][A-Z][A-Z][A-Z][0-9][0-9][0-9][0-9]$/) return 0
    day=substr(value,1,2)+0;month=substr(value,3,3);year=substr(value,6,4)+0
    if (index(" JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC "," " month " ")==0) return 0
    days=month=="FEB" ? (year%4==0 && (year%100!=0 || year%400==0) ? 29 : 28) : (month=="APR" || month=="JUN" || month=="SEP" || month=="NOV" ? 30 : 31)
    return day>=1 && day<=days && year>=1900
}

# Selected runtime licence products stay inside their own SETINIT observation.
# No supplied SID fields, executable SAS statements or order numbers are joined.
function rs_setinit_products(text, line,    clean,value,name,date,cpu,i,key) {
    rs_setinit_lastline=line
    # Charge every original line, including recognized headings and page
    # separators, before trimming or any early return can bypass the limits.
    rs_setinit_bytes+=length(text)+1
    if (rs_setinit_bytes>2097152 || length(text)>1024 ||
        (rs_setinit_start && line-rs_setinit_start>8192)) {
        rs_setinit_seen=1;rs_setinit_problem("setinit_product_section_limit",line)
        # Keep existing scalar-label parsing for subsequent bounded lines;
        # only the product section is rejected after its budget is exhausted.
        return length(text)>1024
    }
    clean=rs_trim(text)
    if (clean ~ /^Original site validation data:?[.]?$/) {
        if (rs_setinit_start) { rs_setinit_problem("setinit_multiple_validation_sections",line); return 1 }
        rs_setinit_start=line;rs_setinit_source=source;rs_setinit_state=1
        return 1
    }
    if (clean=="Product expiration dates:") {
        rs_setinit_seen=1
        if (rs_setinit_state!=1 || rs_setinit_header || !rs_setinit_site) {
            rs_setinit_problem("setinit_unbound_product_section",line);return 1
        }
        rs_setinit_header=line;rs_setinit_state=2
        return 1
    }
    if (clean ~ /^---/ && rs_setinit_state!=2) {
        rs_setinit_seen=1;rs_setinit_problem("setinit_product_outside_section",line);return 1
    }
    if (!rs_setinit_start || rs_setinit_bad) return
    # The SAS listing may repeat an exact page heading between product rows.
    # Formfeed is accepted only as the leading page separator, never in a name.
    value=text;sub(/^\f/,"",value)
    if (value ~ /^[0-9]+[ \t]+The SAS System[ \t]+[0-9][0-9]?:[0-9][0-9][ \t]+[A-Za-z]+,[ \t]+[A-Za-z]+[ \t]+[0-9][0-9]?,[ \t]+[0-9][0-9][0-9][0-9][ \t]*$/) return 1
    if (clean=="") return 1
    # The original-byte guard handles NUL before BusyBox splits input records.
    # Embedding NUL in a regex itself is not portable to that implementation.
    if (!safe(text) || text ~ /[\001-\010\013-\037\177]/) {
        rs_setinit_problem("setinit_unsafe_or_long_product_line",line);return 1
    }
    if (rs_setinit_state==1) {
        if (clean ~ /^Site number:[ \t]*[0-9]+[.]?$/) {
            value=clean;sub(/^Site number:[ \t]*/,"",value);sub(/[.]$/,"",value)
            if (rs_setinit_site && value!=rs_setinit_site) rs_setinit_problem("setinit_conflicting_section_site",line)
            else {rs_setinit_site=value;rs_setinit_site_line=line}
        }
        return
    }
    if (rs_setinit_state==3) {
        if (clean ~ /^(real time|cpu time)[ \t]+[0-9.]+[ \t]+seconds$/) return 1
        rs_setinit_problem("setinit_unrecognized_section_trailer",line);return
    }
    if (clean=="NOTE: PROCEDURE SETINIT used (Total process time):") {rs_setinit_state=3;return 1}
    if (clean !~ /^---[^ \t].+[ \t]+[0-9][0-9][A-Z][A-Z][A-Z][0-9][0-9][0-9][0-9][ \t]+\(CPU [A-Za-z][A-Za-z0-9_-]*\)$/) {
        rs_setinit_problem("setinit_unrecognized_product_line",line);return
    }
    cpu=clean;sub(/^.*\(CPU /,"",cpu);sub(/\)$/,"",cpu)
    value=clean;sub(/[ \t]+\(CPU [A-Za-z][A-Za-z0-9_-]*\)$/, "", value)
    date=substr(value,length(value)-8);name=substr(value,4,length(value)-12);name=rs_trim(name)
    if (length(name)>256 || length(cpu)>64 || (name !~ /^[A-Za-z0-9][A-Za-z0-9 .,\/&()_+:-]*$/ && name != "SAS/SHARE*NET") || !safe(name) || !rs_setinit_date(date)) {
        rs_setinit_problem("setinit_unsupported_product_fields",line);return
    }
    if (++rs_setinit_product_lines>4096) {rs_setinit_problem("setinit_product_count_limit",line);return}
    key=tolower(name)
    if (key in rs_setinit_index) {
        i=rs_setinit_index[key]
        if (rs_setinit_name[i]!=name || rs_setinit_expiry[i]!=date || rs_setinit_cpu[i]!=cpu) {
            rs_setinit_problem("setinit_conflicting_product_fields",line);return
        }
        rs_setinit_lines[i]=rs_setinit_lines[i] "," line
    } else {
        if (rs_setinit_count>=1024) {rs_setinit_problem("setinit_product_count_limit",line);return}
        i=++rs_setinit_count;rs_setinit_index[key]=i
        rs_setinit_name[i]=name;rs_setinit_expiry[i]=date;rs_setinit_cpu[i]=cpu;rs_setinit_lines[i]=line
    }
    return 1
}

function rs_setinit_json(    complete,i,result,projection) {
    if (!rs_setinit_seen) return ""
    complete=rs_setinit_eof && rs_setinit_start && rs_setinit_header && rs_setinit_count && !rs_setinit_bad && !rs_log_error && !rs_failed && !rs_batch_error && !rs_runtime_host_conflict && rs_runtime_host!="" && \
        rs_license_source==rs_setinit_source && !rs_license_conflict["site_number"] && rs_license["site_number"]==rs_setinit_site && \
        rs_probe_ok["licence_status_log_routing"] && !rs_probe_bad["licence_status_log_routing"] && rs_probe_ok["licence_status"] && !rs_probe_bad["licence_status"]
    if (!complete && !rs_setinit_bad) rs_setinit_problem("setinit_product_projection_incomplete",rs_setinit_header ? rs_setinit_header : rs_setinit_start)
    result=",\"products\":["
    if (complete) for (i=1;i<=rs_setinit_count;i++) {
        result=(result) (i>1 ? "," : "") "{\"name\":" jquote(rs_setinit_name[i]) ",\"expiry_date\":" jquote(rs_setinit_expiry[i]) ",\"cpu\":" jquote(rs_setinit_cpu[i]) ",\"site_number\":" jquote(rs_setinit_site) ",\"lines\":[" rs_setinit_lines[i] "],\"section_header_line\":" rs_setinit_header "}"
    }
    projection="{\"kind\":\"setinit_product_expiration_v1\",\"complete\":" (complete ? "true" : "false") ",\"section_start_line\":" (rs_setinit_start+0) ",\"header_line\":" (rs_setinit_header+0) ",\"site_line\":" (rs_setinit_site_line+0) ",\"end_line\":" (rs_setinit_lastline+0) ",\"site_number\":" jquote(rs_setinit_site) ",\"closure\":\"end_of_file_and_successful_proc_status_required\"}"
    return result "],\"runtime_product_projection\":" projection
}

function rs_emit_logs(    oldhost,oldsource,oldsha,i,j,names,field,k,json,lines,conflicts,status,n) {
    oldhost = host
    oldsource = source
    oldsha = source_sha
    host = rs_runtime_host_conflict ? "" : rs_runtime_host
    n = split("custom_version image_version", names, " ")
    for (i = 1; i <= rs_product_current; i++) {
        json = "{\"product\":" jquote(rs_product_name[i]) ",\"kind\":\"product_status\""
        lines = "{\"product\":" rs_product_line[i]
        conflicts = ""
        k = 0
        for (j = 1; j <= n; j++) {
            field = i SUBSEP names[j]
            if (field in rs_product_value) {
                json = json "," jquote(names[j]) ":" (rs_product_conflict[field] ? "null" : jquote(rs_product_value[field]))
                lines = lines "," jquote(names[j]) ":" rs_product_fieldline[field]
                k++
                if (rs_product_conflict[field]) conflicts = (conflicts) (conflicts == "" ? "" : ",") jquote(names[j])
            }
        }
        if (!k) continue
        json = json ",\"field_lines\":" lines "},\"conflicting_fields\":[" conflicts "]}"
        source = rs_product_source[i]
        status = rs_log_error || conflicts != "" || host == "" ? "inferred" : "confirmed"
        emit("sas.runtime", json, status, "sas_session", "PRODUCT_STATUS selected fields", rs_product_line[i])
    }
    json = "{"
    lines = "{"
    conflicts = ""
    k = 0
    n = split("site_name site_number expiry_date platform current_version", names, " ")
    for (i = 1; i <= n; i++) {
        field = names[i]
        if (!(field in rs_license)) continue
        json = (json) (k ? "," : "") jquote(field) ":" (rs_license_conflict[field] ? "null" : jquote(rs_license[field]))
        lines = (lines) (k ? "," : "") jquote(field) ":" rs_license_line[field]
        if (rs_license_conflict[field]) conflicts = (conflicts) (conflicts == "" ? "" : ",") jquote(field)
        k++
    }
    if (k) {
        source = rs_license_source
        source_sha = rs_license_sha
        json = json ",\"field_lines\":" lines "},\"conflicting_fields\":[" conflicts "]" rs_setinit_json() "}"
        status = rs_log_error || conflicts != "" || host == "" ? "inferred" : "confirmed"
        emit("sas.license", json, status, "sas_session", "SETINIT selected labels", 1)
    }
    host = oldhost
    source = oldsource
    source_sha = oldsha
}

function rs_graph(line, valid,    uri,type,attr,k,n,target,association) {
    if (!valid) return
    uri = rs_row["uri"]
    type = rs_row["query_type"]
    if (uri == "" || type == "") return
    if (rs_base != "metadata-objects.csv" && rs_base != "metadata-attributes.csv" && rs_base != "metadata-associations.csv") return
    if (!(uri in rs_type)) {
        if (++rs_objects > 20000) { rs_problem("endpoint_object_limit", line); return }
        rs_type[uri] = type
        rs_uri_order[rs_objects] = uri
        rs_object_source[uri] = source
        rs_object_line[uri] = line
        rs_object_host[uri] = rs_row["host"]
    } else if (rs_type[uri] != type) rs_type_conflict[uri] = 1
    if (rs_base == "metadata-objects.csv") {
        rs_object_source[uri] = source
        rs_object_line[uri] = line
        rs_object_host[uri] = rs_row["host"]
    }
    if (rs_base == "metadata-attributes.csv" && rs_row["status"] == "ok" && rs_row["return_code"] == "0") {
        attr = rs_row["attribute"]
        k = uri SUBSEP attr
        if (k in rs_attr && rs_attr[k] != rs_row["value"]) rs_attr_conflict[k] = 1
        else {
            rs_attr[k] = rs_row["value"]
            rs_attr_source[k] = s94_source_json("CSV row " line "/" attr, line)
        }
    } else if (rs_base == "metadata-associations.csv") {
        target = rs_row["target_uri"]
        association = rs_row["association"]
        if (target == "" || ++rs_edges > 30000) { rs_problem("endpoint_relation_limit", line); return }
        n = rs_edges
        rs_edge_from[n] = uri
        rs_edge_to[n] = target
        rs_edge_name[n] = association
        rs_edge_source[n] = s94_source_json("CSV row " line "/" association, line)
        rs_alladj[uri] = rs_alladj[uri] " " n
        rs_alladj[target] = rs_alladj[target] " " n
        if (association == "SourceConnections" || association == "UsingComponents" || association == "UsedByComponents") {
            rs_adj[uri] = rs_adj[uri] " " n
            rs_adj[target] = rs_adj[target] " " n
        }
    }
}

function rs_get(uri, name,    k) {
    k = uri SUBSEP name
    return rs_attr_conflict[k] ? "" : rs_attr[k]
}

function rs_edge_json(n) {
    return "{\"source_uri\":" jquote(rs_edge_from[n]) ",\"association\":" jquote(rs_edge_name[n]) \
           ",\"target_uri\":" jquote(rs_edge_to[n]) ",\"source\":" rs_edge_source[n] "}"
}

function rs_contexts(uri,    queue,depth,visited,parent,parentedge,adj,head,tail,node,i,n,nextnode,e,json,items,path,current,walk) {
    head = tail = 1
    queue[tail] = uri
    visited[uri] = 1
    depth[uri] = 0
    json = "["
    items = 0
    rs_context_complete = 1
    while (head <= tail) {
        node = queue[head++]
        if (rs_type[node] == "ServerContext" && !rs_type_conflict[node]) {
            path = ""
            current = node
            walk = 0
            while (current != uri && current in parent && walk++ < 4) {
                e = parentedge[current]
                path = (path) (path == "" ? "" : ",") rs_edge_json(e)
                current = parent[current]
            }
            json = (json) (items++ ? "," : "") "{\"uri\":" jquote(node) ",\"name\":" s94_string(rs_get(node,"Name")) ",\"relationship_path\":[" path "]}"
            if (items >= 32) { rs_context_complete = 0; break }
        }
        n = split(rs_adj[node], adj, " ")
        for (i = 1; i <= n; i++) {
            e = adj[i]
            if (e == "") continue
            nextnode = rs_edge_from[e] == node ? rs_edge_to[e] : rs_edge_from[e]
            if (nextnode in visited) continue
            if (depth[node] >= 4 || tail >= 256) { rs_context_complete = 0; continue }
            visited[nextnode] = 1
            depth[nextnode] = depth[node] + 1
            parent[nextnode] = node
            parentedge[nextnode] = e
            queue[++tail] = nextnode
        }
    }
    return json "]"
}

function rs_emit_endpoints(    i,uri,n,names,j,name,k,refs,conflicts,hostvalue,port,protocol,service,url,urlhost,contexts,relations,e,json,status,oldhost,oldsource,edges,edgecount,edgeindex) {
    oldhost = host
    oldsource = source
    n = split("Name HostName Port CommunicationProtocol ApplicationProtocol Service RemoteAddress", names, " ")
    for (i = 1; i <= rs_objects && i <= 20000; i++) {
        uri = rs_uri_order[i]
        if (rs_type[uri] != "TCPIPConnection" && rs_type[uri] != "SASClientConnection") continue
        refs = "{"
        conflicts = ""
        k = 0
        for (j = 1; j <= n; j++) {
            name = names[j]
            if (uri SUBSEP name in rs_attr_source) {
                refs = (refs) (k++ ? "," : "") jquote(name) ":" rs_attr_source[uri SUBSEP name]
                if (rs_attr_conflict[uri SUBSEP name]) conflicts = (conflicts) (conflicts == "" ? "" : ",") jquote(name)
            }
        }
        refs = refs "}"
        hostvalue = rs_get(uri,"HostName")
        port = rs_get(uri,"Port")
        protocol = rs_get(uri,"CommunicationProtocol")
        service = rs_get(uri,"Service")
        url = ""
        if (hostvalue ~ /^[A-Za-z0-9_.:-]+$/ && port ~ /^[0-9]+$/ && port + 0 > 0 && port + 0 < 65536 &&
            protocol ~ /^[A-Za-z][A-Za-z0-9+.-]*$/ && (uri SUBSEP "Service" in rs_attr) &&
            !rs_attr_conflict[uri SUBSEP "Service"] && (service == "" || service ~ /^\//) && service !~ /[[:space:]?#]/) {
            urlhost = index(hostvalue, ":") ? "[" hostvalue "]" : hostvalue
            url = protocol "://" urlhost ":" port service
        }
        contexts = rs_contexts(uri)
        relations = ""
        k = 0
        edgecount = split(rs_alladj[uri], edges, " ")
        for (edgeindex = 1; edgeindex <= edgecount; edgeindex++) {
            e = edges[edgeindex]
            if (e == "") continue
            if (k >= 200) { rs_context_complete = 0; break }
            relations = (relations) (k++ ? "," : "") rs_edge_json(e)
        }
        json = "{\"uri\":" jquote(uri) ",\"query_type\":" jquote(rs_type[uri]) ",\"name\":" s94_string(rs_get(uri,"Name")) \
               ",\"query_session_host\":" s94_string(rs_object_host[uri]) \
               ",\"host\":" (hostvalue == "" ? "null" : jquote(hostvalue)) ",\"port\":" (port == "" ? "null" : jquote(port)) \
               ",\"protocol\":" (protocol == "" ? "null" : jquote(protocol)) ",\"application_protocol\":" s94_string(rs_get(uri,"ApplicationProtocol")) \
               ",\"service\":" ((uri SUBSEP "Service" in rs_attr) && !rs_attr_conflict[uri SUBSEP "Service"] ? jquote(service) : "null") \
               ",\"url\":" (url == "" ? "null" : jquote(url)) ",\"contexts\":" contexts ",\"relations\":[" relations "]" \
               ",\"field_sources\":" refs ",\"conflicting_attributes\":[" conflicts "],\"context_scan_complete\":" (rs_context_complete ? "true" : "false") \
               ",\"query_completed\":" (rs_meta_summary && rs_meta_step && !rs_meta_bad && !rs_batch_error ? "true" : "false") ",\"operationally_tested\":false}"
        status = conflicts != "" || rs_type_conflict[uri] ? "conflict" : "confirmed"
        # Endpoint host is the configured destination, not the physical host
        # that ran the Metadata query. Preserve the query scope separately.
        host = ""
        source = rs_object_source[uri]
        emit("sas.endpoints", json, status, "recorded_configuration", "metadata graph connection " uri, rs_object_line[uri])
    }
    host = oldhost
    source = oldsource
}

# Discovery is a projection of the same read-only Metadata query. It never
# authorizes filesystem scans, joins components by name, or removes remote
# objects from the existing metadata/endpoints modes.
function rs_is_component(type) {
    return type == "ServerContext" || type == "LogicalServer" ||
           type == "ServerComponent" || type == "SoftwareComponent"
}

function rs_component_type(uri,    publictype,type) {
    publictype = tolower(rs_get(uri, "PublicType"))
    type = rs_type[uri]
    rs_component_identification = "identified"
    if (publictype == "metadataserver" || publictype == "sasmetadataserver") return "metadata_server"
    if (publictype == "workspaceserver" || publictype == "sasworkspaceserver") return "workspace_server"
    if (publictype == "pooledworkspaceserver" || publictype == "saspooledworkspaceserver") return "pooled_workspace_server"
    if (publictype == "storedprocessserver" || publictype == "sasstoredprocessserver") return "stored_process_server"
    if (publictype == "objectspawner" || publictype == "sasobjectspawner") return "object_spawner"
    if (publictype == "batchserver" || publictype == "sasbatchserver") return "batch_server"
    if (publictype == "gridserver" || publictype == "sasgridserver") return "sas_grid_server"
    if (publictype == "webserver" || publictype == "saswebserver") return "web_server"
    if (publictype == "webapplicationserver" || publictype == "saswebapplicationserver") return "web_app_server"
    if (publictype == "olapserver" || publictype == "sasolapserver") return "olap_server"
    if (publictype == "connectserver" || publictype == "sasconnectserver") return "connect_server"
    if (type == "ServerContext") return "metadata_server_context"
    if (type == "LogicalServer") return "metadata_logical_server"
    rs_component_identification = "candidate"
    return type == "SoftwareComponent" ? "metadata_software_component" : "metadata_server_component"
}

function rs_host_value(value) {
    return length(value) <= 255 && value ~ /^[A-Za-z0-9_.:-]+$/ && safe(value)
}

function rs_machine_locality(uri,    dns,shortname,observed_host,observed_fqdn) {
    if (rs_type_conflict[uri] || rs_attr_conflict[uri SUBSEP "DNSName"] ||
        rs_attr_conflict[uri SUBSEP "HostName"]) return "conflict"
    if (rs_type[uri] != "Machine") return "undetermined"
    dns = rs_get(uri, "DNSName")
    shortname = rs_get(uri, "HostName")
    if (!rs_host_value(dns)) dns = ""
    if (!rs_host_value(shortname)) shortname = ""
    observed_host = ENVIRON["S94_LOCAL_HOST"]
    observed_fqdn = ENVIRON["S94_LOCAL_FQDN"]
    if (!rs_host_value(observed_host)) observed_host = ""
    if (!rs_host_value(observed_fqdn)) observed_fqdn = ""
    if ((dns == "" && shortname == "") || (observed_host == "" && observed_fqdn == "")) return "undetermined"
    if ((dns != "" && (dns == observed_host || dns == observed_fqdn)) ||
        (shortname != "" && (shortname == observed_host || shortname == observed_fqdn))) return "local"
    return "remote"
}

function rs_component_machines(uri,    edges,n,i,e,target,seen,items,json,dns,shortname,locality,hostvalue,refs,names,j,k,name) {
    json = "["
    items = 0
    rs_component_host = ""
    rs_component_locality = "undetermined"
    rs_component_multiple_machines = 0
    rs_component_unresolved_machine = 0
    n = split(rs_alladj[uri], edges, " ")
    if (n > 200) rs_component_complete = 0
    for (i = 1; i <= n && i <= 200; i++) {
        e = edges[i]
        if (rs_edge_from[e] != uri || rs_edge_name[e] != "AssociatedMachine") continue
        target = rs_edge_to[e]
        if (target in seen) continue
        seen[target] = 1
        locality = rs_machine_locality(target)
        if (locality == "conflict") rs_component_conflict = 1
        if (locality == "undetermined") {
            rs_component_unresolved_machine = 1
            rs_component_complete = 0
        }
        dns = rs_get(target, "DNSName")
        shortname = rs_get(target, "HostName")
        hostvalue = rs_host_value(dns) ? dns : rs_host_value(shortname) ? shortname : ""
        if (locality == "conflict" || rs_type[target] != "Machine") hostvalue = ""
        refs = "{"
        k = 0
        split("Name DNSName HostName", names, " ")
        for (j = 1; j <= 3; j++) {
            name = names[j]
            if (target SUBSEP name in rs_attr_source)
                refs = (refs) (k++ ? "," : "") jquote(name) ":" rs_attr_source[target SUBSEP name]
        }
        json = (json) (items++ ? "," : "") "{\"uri\":" jquote(target) ",\"name\":" s94_string(rs_get(target,"Name")) \
               ",\"dns_name\":" (dns != "" ? jquote(dns) : "null") ",\"host_name\":" (shortname != "" ? jquote(shortname) : "null") \
               ",\"host\":" (hostvalue != "" ? jquote(hostvalue) : "null") ",\"locality\":" jquote(locality) \
               ",\"relationship\":" rs_edge_json(e) ",\"field_sources\":" refs "}}"
        if (items == 1) {
            rs_component_host = hostvalue
            rs_component_locality = locality
        }
    }
    if (items > 1) {
        rs_component_host = ""
        rs_component_locality = "undetermined"
        rs_component_multiple_machines = 1
    }
    if (rs_component_conflict) {
        rs_component_host = ""
        rs_component_locality = "conflict"
    }
    return json "]"
}

function rs_component_relations(uri,    edges,n,i,e,json,items) {
    n = split(rs_alladj[uri], edges, " ")
    if (n > 200) rs_component_complete = 0
    json = "["
    items = 0
    for (i = 1; i <= n && i <= 200; i++) {
        e = edges[i]
        if (e != "") json = (json) (items++ ? "," : "") rs_edge_json(e)
    }
    return json "]"
}

function rs_component_paths(uri,    edges,n,i,e,target,name,normalized,attribute,value,json,items) {
    n = split(rs_alladj[uri], edges, " ")
    if (n > 200) rs_component_complete = 0
    json = "["
    items = 0
    for (i = 1; i <= n && i <= 200; i++) {
        e = edges[i]
        if (rs_edge_from[e] != uri) continue
        target = rs_edge_to[e]
        if (rs_type_conflict[target]) continue
        attribute = name = ""
        if (rs_type[target] == "Property" &&
            (rs_edge_name[e] == "Properties" || rs_edge_name[e] == "CustomizedProperties")) {
            name = rs_get(target, "PropertyName")
            if (name == "") name = rs_get(target, "Name")
            normalized = tolower(name)
            gsub(/[_ .-]/, "", normalized)
            if (index(" configdir configurationdirectory workingdirectory logdir sasroot sashome sasconfig ", " " normalized " "))
                attribute = "DefaultValue"
        } else if (rs_type[target] == "Directory") {
            name = "DirectoryName"
            attribute = "DirectoryName"
        }
        if (attribute == "") continue
        if (rs_attr_conflict[target SUBSEP attribute]) rs_component_complete = 0
        value = rs_get(target, attribute)
        if (value == "") continue
        json = (json) (items++ ? "," : "") "{\"uri\":" jquote(target) ",\"property\":" jquote(name) \
               ",\"attribute\":" jquote(attribute) ",\"value\":" jquote(value) \
               ",\"source\":" rs_attr_source[target SUBSEP attribute] ",\"relationship\":" rs_edge_json(e) "}"
    }
    return "{\"root\":null,\"scan_root\":null,\"level\":null,\"context\":null,\"metadata_references\":" json "]}"
}

function rs_component_endpoint(uri,path,    hostvalue,port,protocol,refs,names,n,i,name,k,json,conflicts) {
    hostvalue = rs_get(uri, "HostName")
    port = rs_get(uri, "Port")
    protocol = rs_get(uri, "CommunicationProtocol")
    refs = "{"
    conflicts = ""
    k = 0
    n = split("Name HostName Port CommunicationProtocol ApplicationProtocol Service RemoteAddress", names, " ")
    for (i = 1; i <= n; i++) {
        name = names[i]
        if (uri SUBSEP name in rs_attr_source)
            refs = (refs) (k++ ? "," : "") jquote(name) ":" rs_attr_source[uri SUBSEP name]
        if (rs_attr_conflict[uri SUBSEP name]) conflicts = (conflicts) (conflicts != "" ? "," : "") jquote(name)
    }
    if (conflicts != "" || rs_type_conflict[uri]) rs_component_complete = 0
    return "{\"uri\":" jquote(uri) ",\"query_type\":" jquote(rs_type[uri]) ",\"name\":" s94_string(rs_get(uri,"Name")) \
           ",\"host\":" (hostvalue != "" ? jquote(hostvalue) : "null") ",\"port\":" (port != "" ? jquote(port) : "null") \
           ",\"protocol\":" (protocol != "" ? jquote(protocol) : "null") ",\"relationship_path\":[" path "]" \
           ",\"field_sources\":" refs "},\"conflicting_attributes\":[" conflicts "],\"operationally_tested\":false}"
}

function rs_component_endpoints(uri,    queue,depth,visited,parent,parentedge,edges,head,tail,node,i,n,nextnode,e,json,items,path,current,walk) {
    head = tail = 1
    queue[tail] = uri
    visited[uri] = 1
    depth[uri] = 0
    json = "["
    items = 0
    while (head <= tail) {
        node = queue[head++]
        if (rs_type[node] == "TCPIPConnection" || rs_type[node] == "SASClientConnection") {
            path = ""
            current = node
            walk = 0
            while (current != uri && current in parent && walk++ < 4) {
                e = parentedge[current]
                path = rs_edge_json(e) (path != "" ? "," path : "")
                current = parent[current]
            }
            json = (json) (items++ ? "," : "") rs_component_endpoint(node,path)
            if (items >= 200) { rs_component_complete = 0; break }
            continue
        }
        if (!rs_is_component(rs_type[node]) || rs_type_conflict[node]) continue
        n = split(rs_alladj[node], edges, " ")
        if (n > 200) rs_component_complete = 0
        for (i = 1; i <= n && i <= 200; i++) {
            e = edges[i]
            if (e == "") continue
            nextnode = ""
            if (rs_edge_name[e] == "SourceConnections") {
                nextnode = rs_edge_from[e] == node ? rs_edge_to[e] : rs_edge_from[e]
                if (rs_type[nextnode] != "TCPIPConnection" && rs_type[nextnode] != "SASClientConnection") {
                    if (rs_type[nextnode] == "") rs_component_complete = 0
                    nextnode = ""
                }
            } else if (rs_edge_name[e] == "UsingComponents" && rs_edge_from[e] == node)
                nextnode = rs_edge_to[e]
            else if (rs_edge_name[e] == "UsedByComponents" && rs_edge_to[e] == node)
                nextnode = rs_edge_from[e]
            if (nextnode == "" || nextnode in visited) continue
            if (rs_type[nextnode] == "") rs_component_complete = 0
            if (depth[node] >= 4 || tail >= 256) { rs_component_complete = 0; continue }
            visited[nextnode] = 1
            depth[nextnode] = depth[node] + 1
            parent[nextnode] = node
            parentedge[nextnode] = e
            queue[++tail] = nextnode
        }
    }
    return json "]"
}

function rs_emit_components(    oldhost,oldsource,querycomplete,i,uri,type,machines,relations,paths,endpoints,contexts,refs,conflicts,names,n,j,name,k,limitations,json,status,collectionstatus) {
    oldhost = host
    oldsource = source
    querycomplete = rs_meta_summary && rs_meta_step && !rs_meta_bad && !rs_batch_error && !rs_failed && rs_meta_server && rs_meta_repository
    for (name in rs_expected)
        if (index(name, "metadata-") == 1 && !rs_headers[name]) querycomplete = 0
    for (i = 1; i <= rs_objects && i <= 20000; i++) {
        uri = rs_uri_order[i]
        if (!rs_is_component(rs_type[uri])) continue
        source = rs_object_source[uri]
        rs_component_complete = 1
        rs_component_conflict = rs_type_conflict[uri]
        refs = "{"
        conflicts = ""
        k = 0
        n = split("Name PublicType Id MetadataCreated MetadataUpdated", names, " ")
        for (j = 1; j <= n; j++) {
            name = names[j]
            if (uri SUBSEP name in rs_attr_source)
                refs = (refs) (k++ ? "," : "") jquote(name) ":" rs_attr_source[uri SUBSEP name]
            if (rs_attr_conflict[uri SUBSEP name]) {
                conflicts = (conflicts) (conflicts != "" ? "," : "") jquote(name)
                rs_component_conflict = 1
            }
        }
        refs = refs "}"
        type = rs_component_type(uri)
        if (rs_type_conflict[uri]) rs_component_identification = "unknown"
        machines = rs_component_machines(uri)
        relations = rs_component_relations(uri)
        paths = rs_component_paths(uri)
        endpoints = rs_component_endpoints(uri)
        contexts = rs_contexts(uri)
        if (!rs_context_complete) rs_component_complete = 0
        collectionstatus = querycomplete && rs_component_complete && !rs_component_conflict &&
                           rs_component_identification == "identified" ? "completed" : "partial"
        limitations = "\"metadata_visibility_limited_to_authenticated_account\",\"metadata_does_not_collect_physical_configuration\""
        if (!querycomplete) limitations = limitations ",\"metadata_query_incomplete\""
        if (!rs_component_complete) limitations = limitations ",\"component_graph_incomplete_or_limited\""
        if (rs_component_multiple_machines) limitations = limitations ",\"multiple_associated_machines\""
        if (rs_component_unresolved_machine) limitations = limitations ",\"associated_machine_not_resolved\""
        if (rs_component_conflict) limitations = limitations ",\"conflicting_metadata_attributes_or_types\""
        if (rs_component_identification != "identified") limitations = limitations ",\"component_role_not_determined\""
        json = "{\"id\":" jquote("metadata:" uri) ",\"uri\":" jquote(uri) ",\"query_type\":" jquote(rs_type[uri]) \
               ",\"name\":" s94_string(rs_get(uri,"Name")) ",\"public_type\":" s94_string(rs_get(uri,"PublicType")) ",\"type\":" jquote(type) \
               ",\"host\":" (rs_component_host != "" ? jquote(rs_component_host) : "null") ",\"evidence_kind\":\"metadata\"" \
               ",\"locality\":" jquote(rs_component_locality) ",\"scan_root_eligible\":false,\"paths\":" paths \
               ",\"files\":[],\"logs\":[],\"processes\":[],\"services\":[],\"endpoints\":" endpoints \
               ",\"associated_machines\":" machines ",\"relations\":" relations ",\"contexts\":" contexts \
               ",\"query_session_host\":" s94_string(rs_object_host[uri]) ",\"collection_scope\":\"metadata_visible_inventory\"" \
               ",\"physical_configuration_collected\":false,\"identification_status\":" jquote(rs_component_identification) \
               ",\"collection_status\":" jquote(collectionstatus) ",\"query_completed\":" (querycomplete ? "true" : "false") \
               ",\"graph_scan_complete\":" (rs_component_complete ? "true" : "false") ",\"operationally_tested\":false" \
               ",\"field_sources\":" refs ",\"conflicting_attributes\":[" conflicts "],\"sources\":[" \
               s94_source_json("metadata object " uri,rs_object_line[uri]) "],\"limitations\":[" limitations "]}"
        host = rs_component_host
        status = rs_component_conflict ? "conflict" : "confirmed"
        emit("sas.components", json, status, "component_discovery", "metadata component " uri, rs_object_line[uri])
    }
    host = oldhost
    source = oldsource
}
