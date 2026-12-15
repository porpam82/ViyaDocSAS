# Screen the bounded private snapshot independently of report field support.
# Unmodified sources are copied byte for byte. Derivatives keep line numbers.
function omit() { blocked=1; exit 2 }
BEGIN {
    names="(password|passwd|passphrase|metapass|secret|token|credentials?|private[._ -]?key|access[._ -]?key|api[._ -]?key|install(ation)?[._ -]?key|auth(orization)?[._ -]?(code|key)|pwd)"
    if (kind=="commercial") names="(" names "|key|activation[._ -]?code)"
    named="(name|key)[ \t]*=[ \t]*[\042\047][a-z0-9._:-]*" names "[\042\047]"
    xml_attribute="[a-z0-9_.:-]*" names "[ \t]*=[ \t]*(\"[^\"]*\"|'[^']*')"
    assignment=names "[\042\047 \t]*([:=]|[ \t]+[^ \t]|>)"
    if (s94_secret!="") {
        csv_secret=s94_secret
        gsub(/"/,"\"\"",csv_secret)
    }
}
function sensitive(s) {
    return s ~ assignment || s ~ /(^|[^a-z0-9])pass[ \t]*[:=]|\{sas00[0-9]\}|authorization:[ \t]*(bearer|basic)|[a-z][a-z0-9+.-]*:\/\/[^\/[:space:]]+@/ ||
        (s94_secret!="" && (index($0,s94_secret) || index($0,s94_secret_sas) || index($0,csv_secret)))
}
# Keep only complete, independent assignments or option/value pairs on a
# sensitive line. Never split inside quotes or accept an unparsed remainder.
function adjacent_settings(s,    shell,out,unit,sep,removed,pattern) {
    shell=(kind=="shell_env" || kind=="service_control" || kind=="startup")
    if ((!shell && kind!="cfg") || length(s)>8192 || s ~ /[\\\140]/) return ""
    pattern=shell ? "^(export[ \t]+)?[A-Za-z_][A-Za-z0-9_]*=" : "^-[A-Za-z][A-Za-z0-9_]*([ \t]+|=)"
    pattern=pattern "(\"[^\"]*\"|'[^']*'|[A-Za-z0-9_./:+@%=-]+)"
    sub(/^[ \t]+/,"",s)
    sub(/[ \t\r]+$/,"",s)
    while (s!="") {
        if (!match(s,pattern)) return ""
        unit=substr(s,1,RLENGTH)
        s=substr(s,RLENGTH+1)
        if (s!="") {
            if (shell) {
                if (!sub(/^[ \t]*;[ \t]*/,"",s)) return ""
            } else if (!sub(/^[ \t]+/,"",s)) return ""
        }
        if (sensitive(tolower(unit)) || tolower(unit) ~ named) { removed=1; continue }
        if (!safe(unit)) return ""
        out=out sep unit
        sep=shell ? "; " : " "
    }
    return removed && !sensitive(tolower(out)) ? out : ""
}
{
    line=$0
    low=tolower(line)
    if (low ~ /-----begin .*private key|^putty-user-key-file-/) omit()
    if (probe=="os_account" || probe=="os_group") {
        split(line,fields,":")
        if (fields[2] !~ /^(x|!+|\*|)$/) omit()
    }
    # Do not export activation payloads. Retain the SID header, SITEINFO,
    # validity declarations and independent product letter with original lines.
    if (kind=="sid") {
        if (low ~ /^\$_filename=/) activation=low !~ /^\$_filename=[ \t]*tletter[.]txt[ \t\r]*$/
        if (activation && low !~ /^(\$_|[ \t]*(siteinfo|site[ \t]*=|birthday[ \t]*=|expire[ \t]*=|osname[ \t]*=))/) {
            line=""; changed=1
        }
    }
    # Strip only the sensitive attribute where an entire quoted value is visible.
    if (kind=="commercial" || kind=="xml" || kind=="registry_xml_history") {
        # A property name can itself identify a secret stored in a different
        # attribute or in a child. Do not retain an orphaned value.
        if (low ~ named || low ~ ("<[a-z0-9._:-]*" names "[ \t>]")) {
            rest=line; line=""
            while (match(tolower(rest), "<[^<>]*" named "[^<>]*/>")) {
                line=line substr(rest,1,RSTART-1)
                rest=substr(rest,RSTART+RLENGTH)
                changed=1
            }
            line=line rest
            if (tolower(line) ~ named) omit()
            if (tolower(line) ~ ("<[a-z0-9._:-]*" names "[ \t>]") && tolower(line) !~ ("</[a-z0-9._:-]*" names ">")) omit()
        }
        rest=line; line=""
        while (match(tolower(rest),xml_attribute)) {
            line=line substr(rest,1,RSTART-1)
            rest=substr(rest,RSTART+RLENGTH)
            changed=1
        }
        line=line rest
    }
    # Mask an adjacent HTML value even when the cells span lines. A split
    # or unrecognised key field must never cause the next value to be copied.
    if (kind=="order_summary") {
        if (await_cell) {
            if (!match(tolower(line),/<\/t[dh][ \t]*>/)) { print ""; next }
            line=substr(line,RSTART+RLENGTH); await_cell=0
        }
        rest=line; line=""
        while (match(tolower(rest),names "|install(ation)?(&nbsp;|[ \t])+key")) {
            line=line substr(rest,1,RSTART-1); rest=substr(rest,RSTART+RLENGTH)
            if (!match(tolower(rest),/^[ \t:]*(<\/(b|strong|span|font)>[ \t:]*)*<\/t[dh]>[ \t]*(<t[dh][^>]*>)?/)) omit()
            rest=substr(rest,RLENGTH+1); changed=1
            if (match(tolower(rest),/<\/t[dh][ \t]*>/)) rest=substr(rest,RSTART+RLENGTH)
            else { await_cell=1; rest="" }
            line=line "</td><td></td>"
        }
        line=line rest
        # Refuse an ambiguous split label, including inline markup between words.
        if (tolower(line) ~ /install(ation)?([ \t]|<[^>]+>)*(\r?$|key)/) omit()
    }
    low=tolower(line)
    # A blank Java property ends at the physical newline (unless escaped).
    if (kind=="properties" && low ~ /^[a-z0-9._-]+[ \t]*=[ \t\r]*$/) { print line; next }
    if (sensitive(low) || low ~ named) {
        if (low ~ /[\\][ \t\r]*$/ || low ~ /[:=][ \t\r]*$/ ||
            (low ~ ("<" names ">") && low !~ ("</" names ">")) ||
            (low ~ named && low !~ /value[ \t]*=|<\/|\/>/) ||
            low ~ (names "[ \t]*[:=][ \t]*(\"[^\"]*$|'[^']*$)")) omit()
        line=adjacent_settings(line); changed=1
    }
    print line
}
END {
    if (blocked || await_cell || s94_helper_failed) exit 2
    if (changed) print "sanitized" > ENVIRON["S94_CHANGED"]
}
