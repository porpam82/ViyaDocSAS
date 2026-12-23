#!/bin/sh -p
#
# RemoteServices.sh
#
# syslog      Starts the SAS Remote Services
#

# Uncomment the set -x to run in debug mode
# set -x

# Source level_env
. `dirname $0`/../../../level_env.sh

REMOTESERVICESDIR=$LEVEL_ROOT/Web/Applications/RemoteServices

REMOTESERVICESLOGSDIR=$LEVEL_ROOT/Web/Logs

MERGER_PICKLIST=/opt/sas/sashome/SASFoundationServices/9.4/Configurable/apps/RemoteServices/Picklists/merge.picklist
PRIMARY_PICKLIST=/opt/sas/sashome/SASFoundationServices/9.4/Configurable/apps/RemoteServices/Picklists/base/jps.picklist
SECONDARY_PICKLIST1=$SAS_HOME/**/jps.picklist
SECONDARY_PICKLIST2=/opt/sas/sashome/SASPlatformObjectFramework/9.4/plugins/**/rmi/picklist
PICKLIST=$REMOTESERVICESDIR/picklist
# PICKLISTS=$REMOTESERVICESDIR/Picklists/**/picklist:$SAS_HOME/**/jps.picklist

LAUNCHERJAR=$SASVJR_HOME/eclipse/plugins/sas.launcher.jar
CLASSPATH=$REMOTESERVICESDIR:$LAUNCHERJAR

SCRIPT=`basename $0`
SERVERUSER=sasinst




# Are we super user
if id | grep "^uid=0(" >/dev/null 2>&1 ; then
   root=1
else
   root=0
fi

# Get argument
if [ "$1" = "start" ]; then
   arg=start
elif [ "$1" = "stop" ]; then
   arg=stop
elif [ "$1" = "status" ]; then
   arg=status
elif [ "$1" = "restart" ]; then
   arg=restart
elif [ "$1" = "-start" ]; then
   arg=start
elif [ "$1" = "-stop" ]; then
   arg=stop
elif [ "$1" = "-status" ]; then
   arg=status
elif [ "$1" = "-restart" ]; then
   arg=restart
else
   arg=$1
fi

case "$arg" in
   start)
         if [ -f $REMOTESERVICESDIR/server.pid ]; then
            pid=`cat $REMOTESERVICESDIR/server.pid`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Server is already running (pid $pid)"
               exit 0
            fi
            rm $REMOTESERVICESDIR/server.pid
         fi
         if [ $root -eq 1 ]; then
            su - $SERVERUSER -c "$REMOTESERVICESDIR/$SCRIPT start2 &"
         else
            $REMOTESERVICESDIR/$SCRIPT start2 &
         fi
         ;;
   start2)
         "$JAVA_JRE_COMMAND" -Dsas.ext.config="/opt/sas/sashome/sas.java.ext.config" \
         -classpath "$CLASSPATH" \
         -Djava.system.class.loader=com.sas.app.AppClassLoader -Dsas.app.launch.config="$MERGER_PICKLIST" \
         -Dsas.app.repository.path="$SASVJR_REPOSITORYPATH" \
         -Dsas.app.class.path="$REMOTESERVICESDIR" \
         com.sas.framework.picklist.PicklistMerger \
         -primary "$PRIMARY_PICKLIST" \
         "$PICKLIST" \
         "$SECONDARY_PICKLIST1" \
         "$SECONDARY_PICKLIST2" 
         cd $REMOTESERVICESLOGSDIR
         nohup "$JAVA_JRE_COMMAND" -Dsas.ext.config="/opt/sas/sashome/sas.java.ext.config" \
         -classpath "$CLASSPATH"  \
         -Dlog4j.configuration=file:////opt/sas/sasconfig/Lev1/Web/Applications/RemoteServices/log4j.xml \
         -Djava.system.class.loader=com.sas.app.AppClassLoader \
         -Dsas.app.launch.config="$PICKLIST" \
         -Dsas.app.repository.path="$SASVJR_REPOSITORYPATH" \
         -Dsas.app.class.path="$REMOTESERVICESDIR" \
         -Djava.net.preferIPv4Stack=true -Djava.net.preferIPv6Addresses=false -Dmulticast_udp_ip_ttl=0 \
         -Dsas.vjr.dir="$SASVJR_REPOSITORYPATH" -Dsas.lev.dir="$LEVEL_ROOT" -Dsas.home.dir="$SAS_HOME" \
         -Dsas.services.information.types.path="/opt/sas/sashome/SASPlatformObjectFramework/9.4/plugins" \
         -Dsas.vm.identifier=Lev1:5091 \
         -Xms256m -Xmx256m -XX:+UseTLAB -XX:+UseConcMarkSweepGC -XX:+DisableExplicitGC -Dsun.rmi.dgc.client.gcInterval=3600000 -Dsun.rmi.dgc.server.gcInterval=3600000 -Djava.awt.headless=true -Xss256k -XX:NewSize=16m -XX:MaxNewSize=16m -XX:PermSize=64m -XX:MaxPermSize=64m \
         com.sas.framework.services.bootstrap.SASRemoteServices > \
         $REMOTESERVICESLOGSDIR/RemoteServices_console.log 2>&1 &

         pid=$!
         echo $pid > $REMOTESERVICESDIR/server.pid
         echo "Server is started (pid $pid)..."
# Trap signals 9 and 15 and pass on to child process
         trap 'kill $pid' 2 3 15
         wait $!
         rm "$REMOTESERVICESDIR/server.pid"
         echo "Server is stopped"
         echo "Log files are located at: $REMOTESERVICESLOGSDIR"
         ;;
   stop)
         if [ -f $REMOTESERVICESDIR/server.pid ]; then
            pid=`cat $REMOTESERVICESDIR/server.pid`
            kill $pid
            if [ $? -ne 0 ]; then
               echo "pid: $pid"
            fi
         else
            echo "Server is stopped" 
            exit 1
         fi
         ;;
   status)
         if [ -f $REMOTESERVICESDIR/server.pid ]; then
            pid=`cat $REMOTESERVICESDIR/server.pid`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Server is started (pid $pid)"
            else
               echo "Server is stopped"
            fi
         else
            echo "Server is stopped"
         fi
         ;; 
   restart)
         $0 stop
         if [ $? -eq 0 ]; then 
            sleep 10
            $0 start
         fi
         ;;
   *)
         echo "Usage: $SCRIPT {start|stop|status|restart}"
         exit 1
esac

exit 0
