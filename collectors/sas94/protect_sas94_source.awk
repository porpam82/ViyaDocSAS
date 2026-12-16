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
# Screen complete table rows before the line-oriented fallback. SAS HTML
# can wrap a label and its value in several tags and physical lines.
function commercial_rows(s,    out,part,endpos,label,blank,n) {
    while (s!="") {
        if (!html_row) {
            if (!match(tolower(s),/<tr[[:space:]>]/)) return out s
            out=out substr(s,1,RSTART-1)
            s=substr(s,RSTART); html_row=1
        }
        endpos=match(tolower(s),/<\/tr[[:space:]]*>/)
        n=endpos ? endpos+RLENGTH-1 : length(s)
        part=substr(s,1,n)
        # A layout table may wrap the actual data table. Pass its opening
        # markup through the ordinary screen and process the inner row.
        if (match(substr(tolower(part),2),/<tr[[:space:]>]/)) {
            out=out html_buf substr(s,1,RSTART)
            s=substr(s,RSTART+1); html_buf=""
            continue
        }
        if (length(html_buf)+n>131072) omit()
        html_buf=html_buf part
        if (!endpos) return out
        label=tolower(html_buf)
        gsub(/<[^>]*>|&nbsp;|&#160;|&#xa0;|[[:space:]]/,"",label)
        if (match(label,names "|activationcode|activationkey")) {
            # A label without a bounded value may refer to another row.
            if (substr(label,RSTART+RLENGTH) ~ /^[:=]*$/) omit()
            if (label ~ /^(sas)?installationkey:[^:]/) key_row=1
            # Keep unrelated cells in a row of ordinary label/value pairs.
            if (substr(label,RSTART+RLENGTH) !~ (names "|activationcode|activationkey") &&
                match(tolower(html_buf),/<t[dh][^>]*>[[:space:]]*(sas[[:space:]]+)?install(ation)?([[:space:]]|&nbsp;)*key[[:space:]:]*<\/t[dh]>[[:space:]]*<t[dh][^>]*>[^<>]+<\/t[dh]>/)) {
                blank=substr(html_buf,RSTART,RLENGTH)
                out=out substr(html_buf,1,RSTART-1) "<td></td><td></td>"
                html_buf=substr(html_buf,RSTART+RLENGTH)
            } else {
                blank=html_buf
                out=out "<tr></tr>"
                html_buf=""
            }
            gsub(/[^\n]/,"",blank)
            out=out blank html_buf
            changed=1
        } else out=out html_buf
        html_buf=""; html_row=0
        s=substr(s,n+1)
    }
    return out
}
function licence_line(s,    text) {
    # Licence payloads can contain opaque activation strings. Preserve the
    # declaration and technical prefix, never signatures or continuation data.
    text=tolower(s)
    if (text ~ /^[ \t]*(license_prod[ \t]*=[ \t]*[a-z][a-z0-9_.-]*|setnumid[ \t]*=[ \t]*[0-9]+|order[ \t]*=[ \t]*[a-z0-9_-]+)[ \t\r]*$/ && safe(s)) return s
    if (match(text,/^[ \t]*(feature|increment)[ \t]+[a-z0-9_.+-]+[ \t]+[a-z0-9_.-]+[ \t]+[0-9.]+[ \t]+([0-9][0-9]?-[a-z][a-z][a-z]-[0-9][0-9][0-9][0-9]|permanent)([ \t\r]|$)/))
        return substr(s,1,RLENGTH)
    if (text ~ /^[ \t]*(expire|siteinfo|osname|birthday)[ \t=]/ &&
        match(text,/(^|[ \t;])expire[ \t]*=[ \t]*'[0-9][0-9]?[a-z][a-z][a-z][0-9][0-9][0-9][0-9]'d([; \t\r]|$)/))
        return substr(s,RSTART,RLENGTH)
    return ""
}
{
    line=$0
    low=tolower(line)
    if (low ~ /-----begin .*private key|^putty-user-key-file-/) omit()
    if (kind=="lsf_license") {
        if (low ~ /^[ \t]*\$_filename[ \t]*=/) letter=low ~ /^[ \t]*\$_filename[ \t]*=[ \t]*tletter[.]txt[ \t\r]*$/
        if (letter) { print ""; changed=1; next }
        line=licence_line(line)
        if (line!="" && safe(line) && !sensitive(tolower(line))) licence_visible=1
        else line=""
        if (line!=$0) changed=1
        print line
        next
    }
    if (probe=="os_account" || probe=="os_group") {
        split(line,fields,":")
        if (fields[2] !~ /^(x|!+|\*|)$/) omit()
    }
    # Do not export activation payloads. Retain the SID header, SITEINFO,
    # validity declarations and independent product letter with original lines.
    if (kind=="sid") {
        if (flex_continuation || low ~ /^[ \t]*(feature|increment)[ \t]/) {
            # A configured file may already have been selected as a Depot SID.
            line=flex_continuation ? "" : licence_line(line)
            flex_continuation=(low ~ /\\[ \t\r]*$/)
            if (line!=$0) changed=1
        } else if (activation && low ~ /^[ \t]*expire[ \t]*=/) {
            line=licence_line(line)
            if (line!=$0) changed=1
        }
        if (low ~ /^[ \t]*\$_filename[ \t]*=/) activation=low !~ /^[ \t]*\$_filename[ \t]*=[ \t]*tletter[.]txt[ \t\r]*$/
        if (activation && low !~ /^([ \t]*\$_|[ \t]*(siteinfo|site[ \t]*=|birthday[ \t]*=|expire[ \t]*=|osname[ \t]*=))/) {
            line=licence_line(line)
            if (line!=$0) changed=1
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
        if (s94_secret!="" && (index(line,s94_secret) || index(line,s94_secret_sas) || index(line,csv_secret))) omit()
        # SOI introduction can refer to an installation key in a separate
        # table. Suppress the sensitive tail, retaining markup and line numbers.
        # Require an independently masked value row before releasing the file.
        if (notice) {
            if (low ~ /<t[rdh][[:space:]>]|<p[[:space:]>]/) omit()
            if (low ~ /<\/p>/) {
                if (low !~ /<\/p>[[:space:]]*$/) omit()
                notice=0; paragraph=0; print "</p>"; next
            }
            print ""; next
        }
        if (!html_row && low ~ /^[[:space:]]*<p>[[:space:]]*$/) paragraph=1
        if (paragraph && low ~ /<\/p>|<t[rdh][[:space:]>]/) paragraph=0
        if (paragraph && low ~ /<b>(sas[[:space:]]+)?installation[[:space:]]+key<\/b>/) {
            notice=1; referenced=1; changed=1
            print ""; next
        }
        line=commercial_rows(line "\n")
        if (line=="") next
        if (!html_row) sub(/\n$/,"",line)
        # A standalone paragraph may contain both the label and the value.
        # Require a closed boundary and an actual value before masking it.
        rest=line; line=""
        while (match(tolower(rest),/<p([ \t][^>]*)?>[^<>]*<\/p>/)) {
            chunk=substr(rest,RSTART,RLENGTH)
            line=line substr(rest,1,RSTART-1)
            rest=substr(rest,RSTART+RLENGTH)
            if (tolower(chunk) ~ /install(ation)?([ \t]|&nbsp;)*key[ \t]*[:=][ \t]*[^ \t<]/) {
                chunk="<p></p>"; changed=1
            }
            line=line chunk
        }
        line=line rest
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
    if (html_row) printf "%s",line
    else print line
}
END {
    if (kind=="lsf_license" && !licence_visible) exit 2
    if (blocked || await_cell || s94_helper_failed || notice || (referenced && !key_row)) exit 2
    # HTML permits an implied end tag. Keep an unclosed tail only when it
    # passes the screen without requiring a boundary for redaction.
    if (html_row) {
        label=tolower(html_buf)
        if (sensitive(label) || label ~ names || label ~ named) exit 2
        gsub(/<[^>]*>|&nbsp;|&#160;|&#xa0;|[[:space:]]/,"",label)
        if (label ~ (names "|activationcode|activationkey") || label ~ /install(ation)?$/) exit 2
        printf "%s",html_buf
    }
    if (changed) print "sanitized" > ENVIRON["S94_CHANGED"]
}
