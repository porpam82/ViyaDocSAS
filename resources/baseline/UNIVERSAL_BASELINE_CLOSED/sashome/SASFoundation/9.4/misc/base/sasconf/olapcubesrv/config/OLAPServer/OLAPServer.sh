#!/bin/sh -p
#
# OLAPServer.sh
#
# syslog      Starts the SAS OLAP Server
#

# Uncomment the set -x to run in debug mode
# set -x

# Source sasconfig_env
. `dirname $0`/../appservercontext_env.sh

CONFIGDIR=$APPSERVER_ROOT/@iomsrv.olapserver.config.dir.name@
LOGSDIR=@olapcubesrv.logs.dir@
SCRIPT=`basename $0`
SERVERUSER=@os.localhost.userid@

# Source usermods file
. $CONFIGDIR/@olapcubesrv.usermods.script.name@

CMD_OPTIONS="@iomsrv.olapserver.command.options@ $USERMODS_OPTIONS"
COMMAND="$SAS_COMMAND"

# Set config file path
SASCFGPATH="$LEVEL_ROOT/@sas.meta.config.file.name@, $APPSERVER_ROOT/@iomsrv.olapserver.config.file.name@, $APPSERVER_ROOT/@iomsrv.olapserver.config.usermods.file.name@, $CONFIGDIR/@iomsrv.olapserver.config.file.name@, $CONFIGDIR/@iomsrv.olapserver.config.usermods.file.name@"
export SASCFGPATH

# Are we super user
if id | grep '^uid=0(' >/dev/null 2>&1 ; then
   root=1
else
   root=0
fi

# Get argument
case "$1" in
   @server.command.start.option@ | -@server.command.start.option@)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "@script.already.running.msg@ (pid $pid)"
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
         nohup $COMMAND $CMD_OPTIONS > $LOGSDIR/@iomsrv.olapserver.console.log.file.name@ 2>&1 &
         pid=$!
         echo $pid > $CONFIGDIR/$SERVER_PID_FILE_NAME
         echo "@script.started.msg@ (pid $pid)..."
# Trap signals 9 and 15 and pass on to child process
         trap 'kill $pid' 2 3 15
         wait $!
         rm "$CONFIGDIR/$SERVER_PID_FILE_NAME"
         echo "@script.stopped.msg@"
         echo "@script.logs.msg@ $LOGSDIR"
         ;;
   @server.command.stop.option@ | -@server.command.stop.option@)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill $pid
            if [ $? -ne 0 ]; then 
               echo "pid: $pid"
            fi          
         else
            echo "@script.stopped.msg@" 
            exit 0
         fi
         ;;
   @server.command.status.option@ | -@server.command.status.option@)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "@script.started.msg@ (pid $pid)"
            else
               echo "@script.stopped.msg@"
            fi
         else
            echo "@script.stopped.msg@"
         fi
         ;; 
   @server.command.restart.option@ | -@server.command.restart.option@)
         $CONFIGDIR/@iomsrv.olapserver.script.name@ @server.command.stop.option@
         if [ $? -eq 0 ]; then 
            sleep 5
            $CONFIGDIR/@iomsrv.olapserver.script.name@ @server.command.start.option@
         fi   
         ;;
   *)
         echo "Usage: $SCRIPT {-}{@server.command.start.option@|@server.command.stop.option@|@server.command.status.option@|@server.command.restart.option@}"
         exit 1
esac

exit 0
