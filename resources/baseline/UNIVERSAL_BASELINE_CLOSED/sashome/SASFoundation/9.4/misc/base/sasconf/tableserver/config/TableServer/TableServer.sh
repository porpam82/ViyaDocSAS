#!/bin/sh -p
#
# TableServer.sh
#
# syslog      Starts the SAS Table Server
#

# Uncomment the set -x to run in debug mode
# set -x

# Source appserver_env
. `dirname $0`/../../level_env.sh

CONFIGDIR=$LEVEL_ROOT/@iomsrv.tableserver.instance.name@/@iomsrv.tableserver.config.dir.name@
LOGSDIR=@tableserver.logs.dir@
SCRIPT=`basename $0`
SERVERUSER=@os.localhost.userid@
CMD_OPTIONS="@iomsrv.tableserver.command.options@"
COMMAND="$SAS_COMMAND"

# Set config file path
SASCFGPATH="$LEVEL_ROOT/@sas.meta.config.file.name@, $CONFIGDIR/@iomsrv.tableserver.config.file.name@, $CONFIGDIR/@iomsrv.tableserver.config.usermods.file.name@"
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
         if [ -f $CONFIGDIR/server.pid ]; then
            pid=`cat $CONFIGDIR/server.pid`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "@script.already.running.msg@ (pid $pid)"
               exit 0
            fi
            rm $CONFIGDIR/server.pid
         fi
         if [ $root -eq 1 ]; then
            su - $SERVERUSER -c "$CONFIGDIR/$SCRIPT start2_tag &"
         else
            $CONFIGDIR/$SCRIPT start2_tag &
         fi
         ;;
   start2_tag)
         cd $CONFIGDIR
         nohup $COMMAND $CMD_OPTIONS > $LOGSDIR/@iomsrv.tableserver.console.log.file.name@ 2>&1 &
         pid=$!
         echo $pid > $CONFIGDIR/server.pid
         echo "@script.started.msg@ (pid $pid)..."
# Trap signals 9 and 15 and pass on to child process
         trap 'kill $pid' 2 3 15
         wait $!
         rm "$CONFIGDIR/server.pid"
         echo "@script.stopped.msg@"
         echo "@script.logs.msg@ $LOGSDIR"
         ;;
   @server.command.stop.option@ | -@server.command.stop.option@)
         if [ -f $CONFIGDIR/server.pid ]; then
            pid=`cat $CONFIGDIR/server.pid`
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
         if [ -f $CONFIGDIR/server.pid ]; then
            pid=`cat $CONFIGDIR/server.pid`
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
         $0 @server.command.stop.option@
         if [ $? -eq 0 ]; then 
            sleep 5
            $0 @server.command.start.option@
         fi   
         ;;
   *)
         echo "Usage: $SCRIPT {-}{@server.command.start.option@|@server.command.stop.option@|@server.command.status.option@|@server.command.restart.option@}"
         exit 1
esac

exit 0
