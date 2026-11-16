# Read literal OPTIONS only. Never execute/include the installation's SAS file.
# Public mode prints connection fields; secret mode is for a private file only.
# The caller bounds the input and never publishes either the source or secret.
{ text = text $0 "\n"; if (length(text) > 65536) { bad=1; exit 1 } }
function skip(    end) {
    while (pos <= length(text)) {
        if (substr(text,pos,1) ~ /[[:space:]]/) { pos++; continue }
        if (substr(text,pos,2) == "/*") {
            end=index(substr(text,pos+2),"*/")
            if (!end) { bad=1; return }
            pos+=end+3; continue
        }
        break
    }
}
function word(    start) {
    start=pos
    while (substr(text,pos,1) ~ /[A-Za-z0-9_]/ && pos<=length(text)) pos++
    return substr(text,start,pos-start)
}
function value(    quote,c,out,start,closed) {
    quote=substr(text,pos,1)
    if (quote == "\047" || quote == "\042") {
        pos++
        while (pos<=length(text)) {
            c=substr(text,pos++,1)
            if (c==quote) {
                if (substr(text,pos,1)==quote) { out=out c; pos++ }
                else { closed=1; break }
            } else out=out c
        }
        if (!closed || (quote=="\042" && out ~ /[%&]/)) bad=1
    } else {
        start=pos
        while (pos<=length(text) && substr(text,pos,1) !~ /[[:space:];]/ && substr(text,pos,2)!="/*") pos++
        out=substr(text,start,pos-start)
        if (out !~ /^[A-Za-z0-9_.:@{}+\/-]+$/) bad=1
    }
    if (length(out)>4096 || out ~ /[[:cntrl:]]/ || out=="") bad=1
    return out
}
END {
    if (bad) exit 1
    pos=1
    while (pos<=length(text) && !bad) {
        skip()
        if (pos>length(text) || bad) break
        # SAS statement comments are permitted only between statements.
        if (substr(text,pos,1)=="*") {
            end=index(substr(text,pos),";")
            if (!end) { bad=1; break }
            pos+=end; continue
        }
        if (tolower(word())!="options") { bad=1; break }
        count=0
        while (!bad) {
            skip()
            if (substr(text,pos,1)==";") { pos++; if (!count) bad=1; break }
            key=tolower(word())
            if (key !~ /^(metaserver|metaport|metaprotocol|metauser|metapass|metarepository|metaconnect)$/) { bad=1; break }
            skip()
            if (substr(text,pos++,1)!="=") { bad=1; break }
            skip(); val=value()
            if ((key in values) && values[key]!=val) bad=1
            values[key]=val; count++
        }
    }
    if (values["metaserver"] !~ /^[A-Za-z0-9_.:-]+$/ ||
        values["metaport"] !~ /^[0-9]+$/ || values["metaport"]+0<1 || values["metaport"]+0>65535 ||
        values["metarepository"]=="" || values["metauser"]=="" || values["metapass"]=="" ||
        (("metaprotocol" in values) && tolower(values["metaprotocol"])!="bridge")) bad=1
    if (bad) exit 1
    if (mode=="secret") print values["metapass"]
    else if (mode=="public") {
        print "metaserver\t" values["metaserver"]
        print "metaport\t" values["metaport"]
        print "metarepository\t" values["metarepository"]
        print "metauser\t" values["metauser"]
    } else exit 1
}
