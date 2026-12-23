#!/bin/sh -p
#
# Deployment Tester: server.sh
#
# syslog      Starts the SAS Deployment Tester Server
#

# Uncomment the set -x to run in debug mode
# set -x

# ignore SIGPIPE
trap '' 13

# Source level_env
. `dirname $0`/../level_env.sh

INSTALL_ROOT=/opt/sas/sashome/SASDeploymentTesterServer/2.2
CONFIGDIR=/opt/sas/sasconfig/Lev1/DeploymentTesterServer
LOGSDIR=/opt/sas/sasconfig/Lev1/DeploymentTesterServer/Logs
JAVACOMMAND=/opt/sas/sashome/SASPrivateJavaRuntimeEnvironment/9.4/jre/bin/java
PORT=10021
VJR_ROOT=/opt/sas/sashome/SASVersionedJarRepository/eclipse
LAUNCHER_JAR=$VJR_ROOT/plugins/sas.launcher.jar
SCRIPT=`basename $0`


#Set Deployment Tester specific properties
PROPS=
#PROPS="$PROPS -Dcom.sas.dpro.prodInstallsFile=/my/prodinstalls.config"


# Set the CLASSPATH
PROPS="$PROPS -Djava.system.class.loader=com.sas.app.AppClassLoader"
PROPS="$PROPS -Dsas.app.launch.picklist=$INSTALL_ROOT/picklist"
PROPS="$PROPS -Dsas.app.repository.path=$VJR_ROOT"
PROPS="$PROPS -Dsas.app.class.dirs=$CONFIGDIR/lib"
PROPS="$PROPS -Dsas.ext.config=/opt/sas/sashome/sas.java.ext.config"
PROPS="$PROPS -classpath $LAUNCHER_JAR"
PROPS="$PROPS -Xms64m -Xmx64m"


# Set the PID file
PIDFILE=$CONFIGDIR/$SERVER_PID_FILE_NAME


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
         $0 start2_tag &
         ;;
   start2_tag)
         cd $CONFIGDIR

         #
         # Remove old Provider log files
         #
         echo "INFO: Removing old log files."
         echo "INFO: rm workspace/Provider.log workspace/Provider.log.lck"
         rm -f workspace/Provider.log workspace/Provider.log.lck

         #
         # Start the Server
         #
         echo "INFO: Starting the Deployment Tester Server"
         # Set log file permission to 644
         FILE=$LOGSDIR/DeploymentTesterServer_sasserver01.log
         if [ -e "$FILE" ]; then
         # If file exists, modify permissions to 644
            chmod 644 "$FILE"
            echo "Permissions for $FILE changed to 644."
         else
         # If file does not exist, create the file and set permissions to 644
            touch "$FILE"
            chmod 644 "$FILE"
            echo "$FILE created with permissions 644."
         fi
                 
         DEBUGOPTIONS=
         #DEBUGOPTIONS="wrapper.java.additional.1=-Xdebug -Xrunjdwp:transport=dt_socket,address=<remotedebugport>,server=y,suspend=n"
         OPTIONS="-p${PORT}"
         _BPX_SHAREAS=NO ${JAVACOMMAND} $PROPS $DEBUGOPTIONS com.sas.dpro.provider.ProviderImpl $OPTIONS >> $LOGSDIR/DeploymentTesterServer_sasserver01.log >/dev/null 2>&1 &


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
