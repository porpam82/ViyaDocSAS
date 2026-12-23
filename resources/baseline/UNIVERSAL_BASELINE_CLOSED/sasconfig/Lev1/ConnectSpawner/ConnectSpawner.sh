#!/bin/sh -p
#
# ConnectSpawner.sh
#
# syslog      Starts the SAS/CONNECT Spawner
#

# Uncomment the set -x to run in debug mode
# set -x

# Source appserver_env
. `dirname $0`/../level_env.sh

# Set USEMETADATA to 1 if you want to use the metadata to configure your SAS/CONNECT Spawner.
# Set USEMETADATA to 0 if you want to manually configure your SAS/CONNECT Spawner.
USEMETADATA=1

CONFIGDIR=$LEVEL_ROOT/ConnectSpawner
LOGSDIR=/opt/sas/sasconfig/Lev1/ConnectSpawner/Logs
SASENV=$SASROOT/bin/sasenv
OMRCFG=$CONFIGDIR/metadataConfig.xml
SPWNNAME='Connect Spawner - sasserver01'
SERVERUSER=sasinst
CONNPORT=7551
MGMTPORT=7541

# Source usermods file
. $CONFIGDIR/ConnectSpawner_usermods.sh

CMD_OPTIONS=" -sspi  $USERMODS_OPTIONS"
CNCTCMD="$SASROOT/utilities/bin/cntspawn"
SASCMD=/opt/sas/sasconfig/Lev1/SASApp/ConnectServer/ConnectServer.sh
SCRIPT=`basename $0`

if [ "$SAS_INSTALL_ROOT" = "" ] ; then
    SAS_INSTALL_ROOT=$SASROOT
    export SAS_INSTALL_ROOT
fi

# Are we super user
if id | grep '^uid=0(' >/dev/null 2>&1 ; then
   root=1
else
   root=0
fi

case "$1" in
   start | -start)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Spawner is already running (pid $pid)"
               exit 0
            fi
            rm $CONFIGDIR/$SERVER_PID_FILE_NAME
         fi
         if [ $root -eq 1 ]; then
            su - $SERVERUSER -c "$CONFIGDIR/$SCRIPT start2_tag &"
         else
            $CONFIGDIR/$SCRIPT start2_tag &
         fi
         ;;
   start2_tag)
         cd $CONFIGDIR
         . $SASENV
         if [ $USEMETADATA -eq 1 ]; then
            nohup $CNCTCMD $CMD_OPTIONS -xmlconfigfile $OMRCFG -logconfigloc $CONFIGDIR/logconfig.xml -sasspawnercn "$SPWNNAME" > $LOGSDIR/connectspawner_sasserver01_console.log 2>&1 &
         else
            nohup $CNCTCMD $CMD_OPTIONS -netencralg SASProprietary -service $CONNPORT -logconfigloc $CONFIGDIR/logconfig.xml -mgmtPort "$MGMTPORT" -sascmd $SASCMD > $LOGSDIR/connectspawner_sasserver01_console.log 2>&1 &
         fi

         pid=$!
         echo $pid > $CONFIGDIR/$SERVER_PID_FILE_NAME
         echo "Spawner is started (pid $pid)..."
# Trap signals 9 and 15 and pass on to child process
         trap 'kill $pid' 2 3 15
         wait $!
         rm "$CONFIGDIR/$SERVER_PID_FILE_NAME"
         echo "Spawner is stopped"
         echo "Log files are located at: $LOGSDIR"
         ;;
   stop | -stop)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill $pid
            if [ $? -ne 0 ]; then
               echo "pid: $pid"
            fi
         else
            echo "Spawner is stopped"
            exit 0
         fi
         ;;
   status | -status)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Spawner is started (pid $pid)"
            else
               echo "Spawner is stopped"
            fi
         else
            echo "Spawner is stopped"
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
