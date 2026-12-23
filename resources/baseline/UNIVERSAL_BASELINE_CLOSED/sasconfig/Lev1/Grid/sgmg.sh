#!/bin/sh -p
#***************************************************************************/
#*                                                                         */
#*                      SGMG Execution Script                              */
#*                                                                         */
#***************************************************************************/

# Uncomment the set -x to run in debug mode
# set -x

unset SSLCALISTLOC
unset SSLCERTLOC
unset SSLPVTKEYLOC
unset SSLPVTKEYPASS

# Define variables from system and config options
SCRIPT=`basename $0`
HOSTNAME=`hostname | awk -F. '{ printf $1 }' `
SGMG_PID_FILE_NAME="sgmg.$HOSTNAME.pid"
SERVERUSER=sasinst
CONFIGDIR=/opt/sas/sasconfig/Lev1/Grid
LOGSDIR=/opt/sas/sasconfig/Lev1/Grid/Logs
SGMGSHAREDDIR=/opt/sas/swo
SGMGINSTALLDIR=/opt/sas/sashome/SASFoundation/9.4
SECUREMODPATH=
FIPSOPTION=
SSPIOPTION=

# Source usermods file
if [ -f $CONFIGDIR/sgmg_usermods.sh ]
then
  . $CONFIGDIR/sgmg_usermods.sh
fi

# Set up execution information
SGMGCMD=$SGMGINSTALLDIR/utilities/bin/sgmg
CMD_OPTIONS="-CONFIG $SGMGSHAREDDIR/sgmg.cfg -logconfigloc $CONFIGDIR/logconfig.xml $SSPIOPTION $FIPSOPTION $USERMODS_OPTIONS"

LD_LIBRARY_PATH=/opt/sas/sashome/SASFoundation/9.4/sasexe:$LD_LIBRARY_PATH
export LD_LIBRARY_PATH

if [  "" != "" ] ; then
  LD_LIBRARY_PATH=:$LD_LIBRARY_PATH
  export LD_LIBRARY_PATH
fi

# If there is a keytab present for the grid, export it here
# and turn off SPNEGO so we only deal with Kerberos
if [ -f "$CONFIGDIR/grid.keytab" ]; then
   KRB5_KTNAME="$CONFIGDIR/grid.keytab"
   export KRB5_KTNAME

   TKSECURE_USE_SPNEGO=false
   export TKSECURE_USE_SPNEGO
fi

# Are we super user
if id | grep '^uid=0(' >/dev/null 2>&1 ; then
   root=1
else
   root=0
fi

case "$1" in
   start | -start)
         if [ -f $CONFIGDIR/$SGMG_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SGMG_PID_FILE_NAME`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Workload Orchestrator daemon is already running. (pid $pid)"
               exit 0
            fi
            rm $CONFIGDIR/$SGMG_PID_FILE_NAME
         fi
         if [ $root -eq 1 ]; then
            su - $SERVERUSER -c "$CONFIGDIR/$SCRIPT start2_tag &"
         else
            $CONFIGDIR/$SCRIPT start2_tag &
         fi
         ;;
   start2_tag)
         cd $CONFIGDIR

         nohup $SGMGCMD $CMD_OPTIONS > $LOGSDIR/grid.console.${HOSTNAME}.log 2>&1 &

         pid=$!
         echo $pid > $CONFIGDIR/$SGMG_PID_FILE_NAME
         echo "Workload Orchestrator daemon is started. (pid $pid)..."
# Trap signals 9 and 15 and pass on to child process
         trap 'kill $pid' 2 3 15
         wait $!
         rm "$CONFIGDIR/$SGMG_PID_FILE_NAME"
         echo "Workload Orchestrator daemon is stopped."
         echo "Log files are located at: $LOGSDIR"
         ;;
   stop | -stop)
         if [ -f $CONFIGDIR/$SGMG_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SGMG_PID_FILE_NAME`
            kill $pid
            if [ $? -ne 0 ]; then
               echo "pid: $pid"
            fi
         else
            echo "Workload Orchestrator daemon is stopped."
            exit 0
         fi
         ;;
   status | -status)
         if [ -f $CONFIGDIR/$SGMG_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SGMG_PID_FILE_NAME`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Workload Orchestrator daemon is started. (pid $pid)"
            else
               echo "Workload Orchestrator daemon is stopped."
            fi
         else
            echo "Workload Orchestrator daemon is stopped."
         fi
         ;;
   restart | -restart)
         $0 stop
         if [ $? -eq 0 ]; then
            sleep 5
            $0 start
         fi
         ;;
   *)
         echo "Usage: $SCRIPT {-}{start|stop|status|restart}"
         exit 1
esac

exit 0
