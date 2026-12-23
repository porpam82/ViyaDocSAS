#!/bin/sh -p
#
# MetadataServer.sh
#
# syslog      Starts the SAS Metadata Server
#

# Uncomment the set -x to run in debug mode
# set -x

# ignore SIGPIPE
trap '' 13

# Source sasconfig_env
. `dirname $0`/../../level_env.sh

# CONFIGDIR - Directory for the server
CONFIGDIR=$LEVEL_ROOT/SASMeta/MetadataServer

# Source usermods file
. $CONFIGDIR/MetadataServer_usermods.sh

# WKSPCONFIGDIR - directory for SASMeta workspace server, used for .sas processing (pause, resume, backup restore, refreshOnline)
WKSPCONFIGDIR=$LEVEL_ROOT/SASMeta

LOGSDIR=/opt/sas/sasconfig/Lev1/SASMeta/MetadataServer/Logs
CMD_OPTIONS=" $USERMODS_OPTIONS"
COMMAND="$SAS_COMMAND"
SCRIPT=`basename $0`
SERVERUSER=sasinst
SASCONFIG=sasv9.cfg
SASUSRCFG=sasv9_usermods.cfg


# Set config path to launch SASMeta workspace environment by default.  Starting the server will set different value
# in the start2_tag and startnocluster2_tag section below.
SASCFGPATH="$WKSPCONFIGDIR/$SASCONFIG, $WKSPCONFIGDIR/$SASUSRCFG"
export SASCFGPATH


# Are we super user
if id | grep "^uid=0(" >/dev/null 2>&1 ; then
   root=1
else
   root=0
fi

PORTCMD=""
netstat > /dev/null 2>&1
if [ $? -eq 0 ]; then
    PORTCMD="netstat"
else
    PORTCMD="ss"
fi

# Get argument
case "$1" in
   recover | -recover | startNoCluster | -startNoCluster | start | -start)
         STARTNOCLUSTER="0"
         if [ "$1" = "recover" -o "$1" = "-recover" ]; then
            # Set tag to be used to launch server for recover
            STARTTAG="recover2_tag"
         else
         if [ "$1" = "startNoCluster" -o "$1" = "-startNoCluster" ]; then
            # Set tag to be used to launch server for nocluster
            STARTTAG="startNoCluster2_tag"
            STARTNOCLUSTER="1"
         else
            #Set tag to be used to launch server for normal operation
            STARTTAG="start2_tag"
         fi
         fi
         
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill -0 $pid > /dev/null 2>&1
            if [ $? -eq 0 ]; then
               echo "Server is already running (pid $pid)"
               exit 0
            fi
            rm $CONFIGDIR/$SERVER_PID_FILE_NAME
         fi
         if [ $root -eq 1 ]; then
            su - $SERVERUSER -c "$CONFIGDIR/$SCRIPT $STARTTAG" &
         else
            $CONFIGDIR/$SCRIPT $STARTTAG &
         fi
         pid=$!
         PORT=`grep objectserverparms $CONFIGDIR/$SASCONFIG | sed 's/^.*port=//' | sed 's/ .*$//'`
         timeout=600
         interval=5
         elapsed=0
         notification=0

         echo "Waiting up to $timeout seconds for Metadata Server to listen to port $PORT."
         until [ $elapsed -ge $timeout -o `$PORTCMD -an |grep LISTEN | grep "[:,.]$PORT " | wc -l` -ge 1 ]
            do
               if [ $notification -ge 60 ]
                 then
                     echo "$elapsed of $timeout seconds have elapsed waiting for server to start."
                     notification=0
                 fi
               kill -0 $pid 2> /dev/null
               if [ $? -ne 0 ]
                 then
                    break
                 fi
               sleep $interval
               notification=`expr $notification + $interval`
               elapsed=`expr $elapsed + $interval`
            done
         kill -0 $pid 2> /dev/null
         if [ $? = 0 ]
            then
              if [ $elapsed -ge $timeout ]
                 then
                   echo "Metadata server did not respond in the time expected."
                   echo "Log files are located at: $LOGSDIR"
                   exit 2
                 else
                   echo "Metadata server is responding."
                 fi
            else
                echo "Metadata server failed to start, check the log for errors."
                echo "Log files are located at: $LOGSDIR"
                exit 3
            fi
         if [ "$STARTNOCLUSTER" = "1" ]; then
            $0 pauseAdmin_tag 
         fi
         ;;
   start2_tag | startNoCluster2_tag | recover2_tag)  
         # this form is not usually invoked directly
         # The config path for metadata server should have been set by previous
         # invocation of this script in the start or startnocluster tags (above).

         if [ "$1" = "startNoCluster2_tag" ]; then
            # Set config file path to include the startnoserver configuration
            SASCFGPATH="$CONFIGDIR/sasv9.cfg, $CONFIGDIR/sasv9_usermods.cfg, $CONFIGDIR/sasv9_nocluster.cfg"
            STARTNOCLUSTER="1"
         else
            # Set config file path to include the server configuration
            SASCFGPATH="$CONFIGDIR/sasv9.cfg, $CONFIGDIR/sasv9_usermods.cfg"
         fi
         #export the config path so that it will be used when we invoke start2
         export SASCFGPATH

         if [ "$1" = "recover2_tag" ]; then
            SYSPARM="-sysparm recover"
            echo "Server will attempt to recover from most recent backup.."
         else
            SYSPARM=""
         fi

         cd $CONFIGDIR
         nohup $COMMAND $CMD_OPTIONS $SYSPARM >> $LOGSDIR/SASMeta_MetadataServer_console_sasserver01.log 2>&1 &
         pid=$!
         echo $pid > $CONFIGDIR/$SERVER_PID_FILE_NAME
         echo "Server is started (pid $pid)..."
         # Trap signals 9 and 15 and pass on to child process
         trap 'kill $pid' 2 3 15
         wait $!
         rm "$CONFIGDIR/$SERVER_PID_FILE_NAME"
         echo "Server is stopped"
         echo "Log files are located at: $LOGSDIR"
         ;;
   stop | -stop)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
            kill $pid
            if [ $? -ne 0 ]; then
               echo "pid: $pid"
            fi

            timeout=90
            interval=1
            elapsed=0

            until [ $elapsed -ge $timeout ]
               do
                  kill -0 $pid 2> /dev/null
                  if [ $? -ne 0 ]
                    then
                       exit 0
                    fi
                  sleep $interval
                  elapsed=`expr $elapsed + $interval`
               done
            echo "Metadataserver would not stop"
            exit 2
         else
            echo "Server is stopped"
            exit 0
         fi
         ;;
   restart | -restart)
         $0 stop
         if [ $? -eq 0 ]; then
            $0 start
         fi
         ;;
   stop_no_error | stop_no_error)
         if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
            kill `cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
         else
            echo "Server is stopped"
            exit 0
         fi
         ;;
   pause | -pause | resume | -resume | status | -status | backup | -backup | restore | -restore | optimizeIMDB | -optimizeIMDB | stopCluster | -stopCluster | pauseAdmin_tag | -pauseAdmin_tag)
   
         # Check server port.  If nothing is listening on the port, then display an error
         # and exit the script.
         if [ `$PORTCMD -an | grep -i LISTEN | grep "[:,.]8561 " | wc -l` -eq 0 ]; then
            echo Server appears to be stopped.  It is not listening on port: 8561.
            exit 4
            fi
   
          case "$1" in
             stopCluster | -stopCluster)  # this form is not usually invoked directly
                   rm -f "$LOGSDIR/stopServer.log"
                   cd $WKSPCONFIGDIR
                   $COMMAND -log $LOGSDIR/stopServer.log \
                            "$CONFIGDIR/stopServer.sas"
                    rc=$?
                    cat $LOGSDIR/stopServer.log
                   if [ $rc -ne 0 ]
                     then
                        echo "Stop request may not have been sent to the metadata server cluster., rc=$rc"
                     else
                        echo "Stop request sent to the metadata server cluster."
                     fi
                   echo "Log files are located at: $LOGSDIR"
                   ;;
             pause | -pause)  # this form is not usually invoked directly
                   rm -f "$LOGSDIR/pauseServer.log"
                   cd $WKSPCONFIGDIR
                   $COMMAND -log $LOGSDIR/pauseServer.log \
                            "$CONFIGDIR/pauseServer.sas"
                    rc=$?
                    cat $LOGSDIR/pauseServer.log
                   if [ $rc -ne 0 ]
                     then
                        echo "Server may not be paused, rc=$rc"
                     else
                        echo "Server is paused"
                     fi
                   echo "Log files are located at: $LOGSDIR"
                   ;;
             resume | -resume)
                   rm -f "$LOGSDIR/resumeServer.log"
                   cd $WKSPCONFIGDIR
                   $COMMAND -log "$LOGSDIR/resumeServer.log" \
                            "$CONFIGDIR/resumeServer.sas"
                    rc=$?
                    cat "$LOGSDIR/resumeServer.log"
                   if [ $rc -ne 0 ]
                     then
                        echo "Server may not be resumed, rc=$rc"
                     else
                        echo "Server is resumed"
                     fi
                   echo "Log files are located at: $LOGSDIR"
                   ;;
             status | -status)
                 if [ -f $CONFIGDIR/$SERVER_PID_FILE_NAME ]; then
                    pid=`cat $CONFIGDIR/$SERVER_PID_FILE_NAME`
                        kill -0 $pid > /dev/null 2>&1
                    if [ $? -eq 0 ]; then
                        echo "Server is started (pid $pid)"
                          rm -f $LOGSDIR/statusServer.log
                          cd $WKSPCONFIGDIR
                          $COMMAND -log $LOGSDIR/statusServer.log \
                                   "$CONFIGDIR/statusServer.sas"
                          rc=$?
                          cat $LOGSDIR/statusServer.log
                              else
                             echo "Server is stopped"
                         fi
                  else
                         echo "Server is stopped"
                  fi
                 ;;
             backup | -backup)
                   rm -f "$LOGSDIR/backupServer.log"
                   rm -f "$LOGSDIR/backupServer.lst"
                   cd $WKSPCONFIGDIR
                   $COMMAND -log "$LOGSDIR/backupServer.log" \
                            -print "$LOGSDIR/backupServer.lst" \
                            "$CONFIGDIR/backupServer.sas"
                    rc=$?
                   if [ -r "$LOGSDIR/backupServer.log" ]
                      then
                         errorCount=`grep ERROR: "$LOGSDIR/backupServer.log" | wc -l`
                      else
                         errorCount=1
                      fi
                   if [ $rc -ne 0 -o $errorCount -gt 0 ]
                     then
                        echo "Server may not be backed up, rc=$rc errorCount=$errorCount"
                     else
                        echo "Server is backed up"
                     fi
                   echo "Log files are located at: $LOGSDIR"
                   echo "Backup option has been deprecated.  Use the 'sas-backup-metadata' command or Metadata Manager in the SAS MC to backup the metadata server."
                   ;;
             pauseAdmin_tag | -pauseAdmin_tag)  # this form is not usually invoked directly
                   rm -f "$LOGSDIR/pauseAdmin.log"
                   rm -f "$LOGSDIR/pauseAdmin.lst"
                   cd $WKSPCONFIGDIR
                   $COMMAND -log "$LOGSDIR/pauseAdmin.log" \
                            -print "$LOGSDIR/pauseAdmin.lst" \
                            "$CONFIGDIR/pauseAdmin.sas"
                    rc=$?
                   if [ -r "$LOGSDIR/pauseAdmin.log" ]
                      then
                         errorCount=`grep ERROR: "$LOGSDIR/pauseAdmin.log" | wc -l`
                      else
                         errorCount=1
                      fi
                   if [ $rc -ne 0 -o $errorCount -gt 0 ]
                     then
                        echo "Server could not be paused to ADMIN state., rc=$rc errorCount=$errorCount"
                     else
                        echo "Server paused to ADMIN access state."
                     fi
                   echo "Log files are located at: $LOGSDIR"
                   ;;
             restore | -restore)
                   echo "Restore option not supported.  Use the 'sas-recover-metadata' command or Metadata Manager in the SAS MC to restore the metadata server from a previous backup."
                   ;;
             optimizeIMDB | -optimizeIMDB)
                   rm -f "$LOGSDIR/optimizeIMDB.log"
                   rm -f "$LOGSDIR/optimizeIMDB.lst"
                   cd $WKSPCONFIGDIR
                   $COMMAND -log "$LOGSDIR/optimizeIMDB.log" \
                            -print "$LOGSDIR/optimizeIMDB.lst" \
                            "$CONFIGDIR/optimizeIMDB.sas"
                    rc=$?
                   if [ -r "$LOGSDIR/optimizeIMDB.log" ]
                      then
                         errorCount=`grep ERROR: "$LOGSDIR/optimizeIMDB.log" | wc -l`
                      else
                         errorCount=1
                      fi
                   if [ $rc -ne 0 -o $errorCount -gt 0 ]
                     then
                        if [ $rc -eq 14 ]
                           then
                              echo "OptimizeIMDB not executed.  OptimizeIMDB should only be executed against a metadata server cluster when it is operating as a single node started with the startNoCluster option."
                           else
                              echo "The analysis for server IMDB optimization may not be complete.  Inspect the SAS log for more information., rc=$rc errorCount=$errorCount"
                           fi
                     else
                        echo "The analysis to optimize the metadata server IMDB is complete.  Optimizations will take effect the next time the server is paused and then resumed or restarted."
                        grep -i "Usage Report:" "$LOGSDIR/optimizeIMDB.log"
                        grep -i "Delta Report:" "$LOGSDIR/optimizeIMDB.log"
                     fi
                   echo "Log files are located at: $LOGSDIR"
                   ;;          esac
     ;;
   *)
         echo "Usage: $SCRIPT {-}{start|stop|stop_no_error|pause|resume|status|backup|restart|optimizeIMDB|startNoCluster|recover|stopCluster}"
         exit 1
esac

exit 0
