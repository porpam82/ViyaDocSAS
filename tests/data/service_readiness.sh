# Synthetic copy of the parameter-only generated PID/log readiness routines.
# It is parser input only. Tests must never execute this file or read any logs.
TAIL="/usr/bin/tail -n "
GREP="grep -a"
RETRY_SERIES="2 3"
SCRIPT_TIME=`date +%Y%m%d%H%M%S`
is_server_up()
{
MATCH=
for st in $RETRY_SERIES
do
sleep $st
if [ -f "$SERVER_PID_FILE" ];
then
{
MATCH=yes
break;
}
fi
done
if [ -z "$MATCH" ];
then
{
return 0;
}
fi
SERVER_PID=`cat "$SERVER_PID_FILE"`
CHKLOG="`echo $SLOGNAME $SCRIPT_TIME $SHOSTNAME $SERVER_PID | awk '{ printf "%s_%s-%s-%s_%s_%s.log", $1, substr($2,1,4),substr($2,5,2),substr($2,7,2), $3, $4 }'`"
if [ "$SCONTEXT" != "NULL" ];
then
CHKLOG="${SCONTEXT}_${CHKLOG}"
fi
MATCH=
for st in $RETRY_SERIES
do
sleep $st
$GREP "$SERVER_UP" "$LOGDIR/$CHKLOG" > /dev/null 2>&1
if [ "$?" -eq 0 ];
then
{
MATCH=`$GREP "$SERVER_UP" "$LOGDIR/$CHKLOG" | awk '{ printf "%s\n", $0 }' | ${TAIL}1`;
check_match;
if [ "$?" -eq 1 ];
then return 1;
fi
}
fi
done
new_day_match;
if [ "$?" -eq 1 ];
then return 1;
else return 0;
fi
}
check_match ()
{
MATCH_TIME="`echo $MATCH | awk '{ printf "%s%s%s%s%s%s",substr($1,1,4),substr($1,6,2),substr($1,9,2),substr($1,12,2),substr($1,15,2),substr($1,18,2) }'`"
if [ $SCRIPT_TIME -le $MATCH_TIME ];
then
return 1;
else
return 0;
fi
}
new_day_match()
{
return 0;
}
