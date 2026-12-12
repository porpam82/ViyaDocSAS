# Shared POSIX awk JSON/provenance primitives for the standalone shell collector.
# No value from a configuration file is executed. Callers must apply safe() to
# each untrusted scalar before jquote(); checking JSON after encoding is unsafe.
BEGIN {
    source = ENVIRON["S94_SOURCE"]
    host = ENVIRON["S94_HOST"]
    collected_at = ENVIRON["S94_COLLECTED_AT"]
    source_sha = ENVIRON["S94_SOURCE_SHA"]
    s94_initial_source = source
    s94_initial_host = host
    s94_initial_sha = source_sha
    for (s94_i = 1; s94_i < 32; s94_i++)
        s94_control[sprintf("%c", s94_i)] = sprintf("\\u%04x", s94_i)
    s94_control[sprintf("%c", 127)] = "\\u007f"
    for (s94_i = 128; s94_i < 256; s94_i++)
        s94_byte[sprintf("%c", s94_i)] = s94_i
    s94_nul = sprintf("%c", 0)
    if (secret_file == "") secret_file = ENVIRON["S94_SECRET_FILE"]
    if (secret_file != "") {
        s94_read = (getline s94_secret < secret_file)
        if (s94_read < 1 || length(s94_secret) > 4096 ||
            s94_secret ~ /[\001-\037\177]/ ||
            (getline s94_extra < secret_file) > 0) {
            close(secret_file)
            s94_helper_failed = 1
            exit 2
        }
        close(secret_file)
        s94_secret_sas = s94_secret
        gsub(/'/, "''", s94_secret_sas)
    }
}

function jquote(s,    out,i,ch) {
    s = s ""
    out = "\""
    for (i = 1; i <= length(s); i++) {
        ch = substr(s, i, 1)
        if (ch == "\\") out = out "\\\\"
        else if (ch == "\"") out = out "\\\""
        else if (ch in s94_control) out = out s94_control[ch]
        else out = out ch
    }
    return out "\""
}

# BusyBox awk can split a physical record at NUL before exposing $0. Map NUL to
# the already forbidden SOH byte in a fixed read-only utility, then reject it.
# No source value becomes code. A single command makes close() observe tr's
# failure, unlike a POSIX tr|wc pipeline whose final status can hide that failure.
function s94_shell_quote(value,    result,i,ch,quote) {
    quote=sprintf("%c",39);result=quote
    for(i=1;i<=length(value);i++) {
        ch=substr(value,i,1)
        result=(result) (ch==quote ? quote "\\" quote quote : ch)
    }
    return result quote
}
function s94_original_byte_command(path,    command) {
    command="LC_ALL=C tr '\\000' '\\001' 2>/dev/null"
    if(path!="" && path!="-")command=command " < " s94_shell_quote(path)
    return command
}
function s94_original_bytes_safe(path,    command,record,read_status,close_status,valid) {
    if(length(s94_nul)>0)return 1
    if(path=="" || path=="-")return 0
    command=s94_original_byte_command(path);valid=1
    while((read_status=(command | getline record))>0)
        if(index(record,sprintf("%c",1)))valid=0
    close_status=close(command)
    return valid && read_status==0 && close_status==0
}

function safe(s,    lower) {
    s = s ""
    if (length(s) > 8192 || s ~ /[\001-\010\013\014\016-\037\177]/ ||
        (length(s94_nul) > 0 && index(s, s94_nul)) || !s94_utf8(s))
        return 0
    if (s94_secret != "" && (index(s, s94_secret) || index(s, s94_secret_sas)))
        return 0
    lower = tolower(s)
    if (lower ~ /\[redacted\]|(password|passwd|pwd|metapass|secret|token|credential|private.?key|access.?key)[[:space:]]*[:=]/ ||
        lower ~ /[a-z][a-z0-9+.-]*:\/\/[^\/[:space:]]*@/ ||
        lower ~ /(^|[^a-z0-9_$])(jdbc|odbc):/ ||
        lower ~ /[a-z][a-z0-9+.-]*:\/\/[^[:space:]]*[?#]/ ||
        lower ~ /-----begin .*private key-----|\{sas00[0-9]\}/)
        return 0
    return 1
}

# The shell sets LC_ALL=C, so awk length/substr operate on bytes. Reject
# invalid UTF-8 rather than write malformed JSON or invent replacement text.
function s94_utf8(s,    i,ch,b,n,j,c,second) {
    for (i = 1; i <= length(s); i++) {
        ch = substr(s, i, 1)
        if (!(ch in s94_byte)) continue
        b = s94_byte[ch]
        if (b >= 194 && b <= 223) n = 1
        else if (b >= 224 && b <= 239) n = 2
        else if (b >= 240 && b <= 244) n = 3
        else return 0
        if (i + n > length(s)) return 0
        second = s94_byte[substr(s, i + 1, 1)]
        if ((b == 224 && second < 160) || (b == 237 && second > 159) ||
            (b == 240 && second < 144) || (b == 244 && second > 143)) return 0
        for (j = 1; j <= n; j++) {
            c = s94_byte[substr(s, i + j, 1)]
            if (c < 128 || c > 191) return 0
        }
        i += n
    }
    return 1
}

function s94_string(s) { return safe(s) ? jquote(s) : "null" }

function s94_source_json(locator, line,    result,filename) {
    filename = source != "" ? source : FILENAME
    if (ENVIRON["S94_SOURCE_KIND"] == "command")
        result = "{\"command\":[" s94_string(filename) "],\"locator\":" s94_string(locator)
    else
        result = "{\"file\":" s94_string(filename) ",\"locator\":" s94_string(locator)
    if ((line "") ~ /^[0-9]+$/ && line + 0 > 0)
        result = result ",\"line\":" (line + 0)
    result = result ",\"collected_utc\":" (collected_at != "" && safe(collected_at) ? jquote(collected_at) : "null")
    if (length(source_sha) == 64 && source_sha ~ /^[0-9a-fA-F]+$/)
        result = result ",\"sha256\":" jquote(tolower(source_sha))
    return result "}"
}

function emit(key, json, status, evidence, locator, line,    h,m) {
    if (s94_helper_failed) return
    h = host != "" && safe(host) ? jquote(host) : "null"
    m = evidence == "manual_user" ? "manual" : "automatic"
    print "{\"key\":" jquote(key) ",\"value\":" json ",\"host\":" h \
          ",\"status\":" jquote(status) ",\"method\":" jquote(m) ",\"evidence_class\":" jquote(evidence) \
          ",\"source\":" s94_source_json(locator, line) "}"
}

# Semantic operation outcome; never let a skip reason hide a real failure.
# Legacy status is retained for existing importers and raw command provenance.
function s94_outcome(status, reason) {
    if (status == "failed" || status == "error") return "FAILED"
    if (s94_diagnostic_class(status, reason) ~ /^(expected_exclusion|optional_omission)$/) return "SKIPPED"
    if (reason ~ /^(explicitly_skipped|optional_not_supplied|operator_excluded_additional_component)$/) return "SKIPPED"
    if (status == "not_applicable") return "NOT_APPLICABLE"
    if (status == "completed" || status == "confirmed") return "SUCCESS"
    return "WARNING"
}

function s94_diagnostic_class(status, reason) {
    if (status == "failed" || status == "error") return "failure"
    if (reason ~ /^(reference|historical_candidate|payload)_(subtree_not_inspected|content_not_interpreted_or_used_as_live_configuration)$/) return "expected_exclusion"
    if (reason == "not_found_within_selected_roots_and_bounds;optional") return "optional_omission"
    if (reason ~ /^(explicitly_skipped|optional_not_supplied|operator_excluded_additional_component)$/) return "operator_skip"
    if (status == "not_applicable") return "not_applicable"
    if (status == "completed" || status == "confirmed") return "success"
    return "significant_warning"
}
