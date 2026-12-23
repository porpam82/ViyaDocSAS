#!/bin/sh -p
#
# DIPJobRunner: server.sh
#
# syslog      Starts the SAS Distributed In-Process Job Runner
#

# Uncomment the set -x to run in debug mode
# set -x

# ignore SIGPIPE
trap '' 13

CONFIGDIR=/opt/sas/sasconfig/Lev1/Web/Applications/SASWIPSchedulingServices9.4/dip
LOGSDIR=/opt/sas/sasconfig/Lev1/Web/Applications/SASWIPSchedulingServices9.4/dip/serviceLog
JAVACOMMAND=/opt/sas/sashome/SASPrivateJavaRuntimeEnvironment/9.4/jre/bin/java
VJR_ROOT=/opt/sas/sashome/SASVersionedJarRepository/eclipse
LAUNCHER_JAR=$VJR_ROOT/plugins/sas.launcher.jar
SCRIPT=`basename $0`
GEMFIRE_LOCATORS=sasserver01.engage.sas.com[41415]



#Set DIP Jobrunner specific VM properties
PROPS=

# Set the CLASSPATH
PROPS="$PROPS -Djava.system.class.loader=com.sas.app.AppClassLoader"
PROPS="$PROPS -Dsas.app.launch.picklist=/opt/sas/sashome/SASWebInfrastructurePlatformSchedulingServices/9.4/Configurable/dip/picklist"
PROPS="$PROPS -Dsas.app.repository.path=$VJR_ROOT"
PROPS="$PROPS -Dsas.cache.locators=$GEMFIRE_LOCATORS" 
#PROPS="$PROPS -Dsas.gemfire.log.file=$CONFIGDIR/gemfire.log"
PROPS="$PROPS -Dsas.gemfire.log.file="
PROPS="$PROPS -Dsas.gemfire.log-level=severe"
PROPS="$PROPS -Dspring.profiles.active=client-locators"
PROPS="$PROPS -Dsas.app.class.dirs=$CONFIGDIR/lib"
#PROPS="$PROPS -Dsas.ext.config=/opt/sas/sashome/sas.java.ext.config"
PROPS="$PROPS -classpath $LAUNCHER_JAR"
PROPS="$PROPS -Xmx128m"
PROPS="$PROPS --add-opens=java.base/sun.nio.ch=ALL-UNNAMED"


# Set the PID file
PIDFILE=$CONFIGDIR/server.pid

# Are we super user
if id | grep '^uid=0(' >/dev/null 2>&1 ; then
   PROPS="$PROPS -Dsas.dip.commandLine.isRoot=true"
fi

# Get argument
case "$1" in
   start | -start)
         if [ -f $PIDFILE ]; then
            pid=`cat $PIDFILE`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Server is already running (pid $pid)"
               exit 0
            fi
            rm $PIDFILE
         fi

         #
         # Remove old Provider log files
         #
         echo "INFO: Removing old log file."
         echo "INFO: rm $LOGSDIR/DIPJobRunnerService.log "
         rm -f $LOGSDIR/DIPJobRunnerService.log

         $0 start2_tag >>$LOGSDIR/DIPJobRunnerService.log 2>&1 &
         ;;
   start2_tag)
         cd $CONFIGDIR

         #
         # Start the Server
         #
         echo "INFO: Starting the Distributed In-Process Command Line Job Runner"
         DEBUGOPTIONS=
         #DEBUGOPTIONS="wrapper.java.additional.1=-Xdebug -Xrunjdwp:transport=dt_socket,address=<remotedebugport>,server=y,suspend=n"
         _BPX_SHAREAS=NO nohup ${JAVACOMMAND} $PROPS $DEBUGOPTIONS com.sas.scheduler.api.servers.ip.engine.mq.client.CommandLineJobServerFromMetadata $CONFIGDIR/DIPJobRunner.properties >> $LOGSDIR/DIPJobRunnerService.log 2>&1 &
         #               nohup ${JAVACOMMAND} $PROPS $DEBUGOPTIONS com.sas.scheduler.api.servers.ip.engine.mq.client.CommandLineJobServerFromMetadata $CONFIGDIR/DIPJobRunner.properties >> $LOGSDIR/DIPJobRunnerService.log 2>&1 &

         pid=$!
         echo $pid > $PIDFILE
         echo "Server is started (pid $pid)..."
         # Trap signals 9 and 15 and pass on to child process
         trap 'kill $pid' 2 3 15
         wait $!
         rm "$PIDFILE"
         echo "Server is stopped"
         ;;
   stop | -stop)
         if [ -f $PIDFILE ]; then
            pid=`cat $PIDFILE`
            kill $pid
         else
            echo "Server is stopped" 
            exit 0
         fi
         ;;
   restart | -restart)
         $0 stop
         if [ $? -eq 0 ]; then 
            sleep 5
            $0 start
         fi   
         ;;
   status | -status)
         if [ -f $PIDFILE ]; then
            pid=`cat $PIDFILE`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Server is started (pid $pid)"
            fi
         else
            echo "Server is stopped"
         fi
         ;; 
   *)
         echo "Usage: $SCRIPT {-}{start|stop|status|restart}"
         exit 1
esac




exit 0
