#!/bin/sh -p
#
# Copyright 2012, SAS Institute Inc., Cary, NC, USA. All Rights Reserved.
#
# webinfdsvrc.sh
# This script controls starting, stopping, and receiving the status of the Web Infrastructure
# Platform Data Server (WIP DS) on Unix Environments.  WIP DS is a PostgreSQL database.
#
# USAGE
# webinfdsvrc.sh {-}{start | stop | status | restart | remoteStart | remoteStop | remoteStatus}
#   -start        - starts the WIP Data Server if it is off and no other PostgreSQL instance is running
#                   in the data directory
#   -stop         - stops the WIP Data Server if it is running locally and does nothing if it detects
#                   another PostgreSQL instance running in the data directory
#   -status       - returns the status of the WIP Data Server as already running, not running, or 
#                   already running from another host (if another PostgreSQL instance is running in
#                   the data directory from another machine)
#   -restart      - stops the WIP DS and the starts it back according to the rules of stop and start
#   -remoteStart  - does the same thing as 'start'
#   -remoteStop   - does the same thing as 'stop'
#   -remoteStatus - does the same thing as 'status'
#
# RELATED FILES
# webinfdsvrc.properties - contains webinfdsvrc.error.x strings that are token substituted in during
#                          deployment.
#                          PRISM: \vertical\Products\WebInfDataServer\Installs\webinfdsvrc\Source\Config\en
# webinfdsvrcTasks.xml   - defines where webinfdsvrc.properties is passed into the tokenizer at
#                          deployment to replace token strings
#                          PRISM: \vertical\vcdSrc\ProdReady\cfgwizard\Utilities
# configuration_targets.properties - defines the script.x strings that are token stubstitued in
#                                    during deployment
#                                    PRISM: \vertical\vcdSrc\ProdReady\cfgwizard\Config\en
# 
#
#
# Uncomment the set -x to run in debug mode
# set -x

setCurrMachineIp()
{

   # Purpose:  This function sets the value of the global variable CURR_MACHINE_IP to the IP address
   #           of the current machine

   if [[ -z "$OSNAME" ]]; then
      echo "ERROR:  \$OSNAME is blank.  Cannot determine IP address.  Exiting ..."
      exit 1
   fi  

   case $OSNAME in
      "AIX"   ) CURR_MACHINE_IP=`/usr/sbin/ifconfig en0 | sed -n '2p' | awk '{print $2}' | sed -e 's/[[:space:]]*$//'` ;;
      "Linux" ) set `hostname -i`
                if (( $# > 1 )); then 
                   CURR_MACHINE_IP="${@:$#}"
                else
                   CURR_MACHINE_IP=$1
                fi ;;
      *       ) CURR_MACHINE_IP=`hostname -i | sed -e 's/[[:space:]]*$//'`
   esac

   if [[ -z "$CURR_MACHINE_IP" ]]; then
      echo "ERROR:  \$CURR_MACHINE_IP is blank.  Cannot determine IP address.  Exiting ..."
      exit 1
   fi  

}


alternative_timeout() {
   time=$1
   command="/bin/sh -c \"$2\""
   expect -c "set echo \"-noecho\"; set timeout $time; spawn -noecho $command; expect timeout { exit 1 } eof { exit 0 }" 
}

# Source appserver_env
. `dirname $0`/../level_env.sh

CONFIGDIR=@webinfdsvrc.config.dir@
BINDIR=@webinfdsvrc.install.dir.bin@
LOGSDIR=@webinfdsvrc.logs.dir@
SCRIPT=`basename $0`
SERVERUSER=@os.localhost.userid@
COMMAND="@webinfdsvrc.command@"
PORT=@iomsrv.webinfdsvrc.port@
DATADIR=@webinfdsvrc.config.data.dir@
PIDFILE=@webinfdsvrc.config.data.dir@/postmaster.pid
HOSTFILE=@webinfdsvrc.config.data.dir@/postmaster.host

# OSNAME: Operating system name or type.  E.g.: AIX, SunOS, or Linux 
OSNAME=`uname`

# CURR_MACHINE_IP: IP address of the current machine, the machine this script is running on
# We want to do an unset command on CURR_MACHINE_IP to make sure we set a fresh value
unset CURR_MACHINE_IP

# Set config file path
# SASCFGPATH="$LEVEL_ROOT/@sas.meta.config.file.name@, $CONFIGDIR/@iomsrv.webinfdsvrc.config.file.name@, $CONFIGDIR/@iomsrv.webinfdsvrc.config.usermods.file.name@"
# export SASCFGPATH

# Are we super user
if id | grep '^uid=0(' >/dev/null 2>&1 ; then
   root=1
else
   root=0
fi

# Get argument
case "$1" in
   @server.command.start.option@ | -@server.command.start.option@)
         # Check for already running instances of PostgreSQL
         if [ -f $PIDFILE ]; then
            pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`

            # Check what host instantiated PostgreSQL
            if [ -f $HOSTFILE ]; then
               pip=`head -1 $HOSTFILE | sed -e 's/[[:space:]]*$//'`

               setCurrMachineIp
               
               # PostgreSQL was previously instantiated locally
               if [ $pip = $CURR_MACHINE_IP ]; then
                  kill -0 $pid > /dev/null 2>&1

                  if [ $? -eq 0 ]; then
                     echo "@script.already.running.msg@ (pid $pid)"
                     exit 0
                  else
                     rm $PIDFILE
                     rm $HOSTFILE
                  fi

               # PostgreSQL was previously instantiated remotely
               else
                  # If the PostgreSQL port on the remote machine is accepting connections it is running, else it most likely crashed
                  if ! [ -x "$(command -v timeout)" ] || ! [ -x "$(command -v bash)" ]; then
                     alternative_timeout 10 "cat < /dev/null > /dev/tcp/$pip/$PORT" >/dev/null
                  else
                     timeout 10 bash -c "cat < /dev/null > /dev/tcp/$pip/$PORT" 2>/dev/null
                  fi
                     
                  if [ $? = 0 ]; then
                     echo "@webinfdsvrc.error.remote.host@ (IP: $pip | pid: $pid)"
                     exit 0
                  fi
               fi

            # PostgreSQL appears to have started but absences of HOST file means it can't be verified
            else
               echo "@webinfdsvrc.error.cannot.confirm.running@ (pid: $pid)"
               echo "   @webinfdsvrc.error.host.not.found@"
               exit 0
            fi
         fi

         # Run server start function
         if [ $root -eq 1 ]; then
            su - $SERVERUSER -c "$CONFIGDIR/$SCRIPT start2_tag &"
            wait $!
         else
            $CONFIGDIR/$SCRIPT start2_tag &
            wait $!
         fi
         ;;
         
   start2_tag)
         cd $BINDIR
         LD_LIBRARY_PATH=@webinfdsvr.install.dir@/lib:$LD_LIBRARY_PATH
         LIBPATH=@webinfdsvr.install.dir@/lib:$LIBPATH
         export LD_LIBRARY_PATH
         export LIBPATH

         nohup $COMMAND start -D "$DATADIR" -o "-p $PORT" > $LOGSDIR/@iomsrv.webinfdsvrc.console.log.file.name@ 2>&1 &
         pid=$!
         
         setCurrMachineIp
         echo ${CURR_MACHINE_IP} > $HOSTFILE

         testStartAttempts=0
         timedOut=False
         while [ ! -f $CONFIGDIR/data/postmaster.pid ]
         do
            sleep 1
            testStartAttempts=`expr "$testStartAttempts" + 1`

            if [ "$testStartAttempts" = 30 ]; then
               timedOut=True
               break
            fi
         done
         if [ "$timedOut" = False ]; then
            pid=`head -1 $CONFIGDIR/data/postmaster.pid`
#           echo $pid > $CONFIGDIR/data/postmaster.pid
            echo "@script.started.msg@ (pid $pid)..."
         else
            echo "Server start timed out..."
         fi


         echo "@script.logs.msg@ $LOGSDIR"
         exit 0
         ;;
         
   @server.command.stop.option@ | -@server.command.stop.option@)
         cd $BINDIR
         LD_LIBRARY_PATH=@webinfdsvr.install.dir@/lib:$LD_LIBRARY_PATH
         LIBPATH=@webinfdsvr.install.dir@/lib:$LIBPATH
         export LD_LIBRARY_PATH
         export LIBPATH
         
         # Ensure server is running on this host
         if [ -f $PIDFILE ]; then
            pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`
            if [ -f $HOSTFILE ]; then
               pip=`head -1 $HOSTFILE | sed -e 's/[[:space:]]*$//'`

               setCurrMachineIp
               
               if [ $pip != $CURR_MACHINE_IP ]; then
                  # If the PostgreSQL port on the remote machine is accepting connections it is running, else it most likely crashed
                  if ! [ -x "$(command -v timeout)" ] || ! [ -x "$(command -v bash)" ]; then
                     alternative_timeout 10 "cat < /dev/null > /dev/tcp/$pip/$PORT" >/dev/null
                  else
                     timeout 10 bash -c "cat < /dev/null > /dev/tcp/$pip/$PORT" 2>/dev/null
                  fi
                  
                  if [ $? = 0 ]; then
                     echo "@webinfdsvrc.error.remote.host@ (IP: $pip | pid: $pid)"
                     echo "   @webinfdsvrc.error.not.stopped@ (host: $pip)"
                     exit 0
                  else
                     echo "@webinfdsvrc.error.already.stopped@"
                     exit 0
                  fi

               fi
               
               rm $HOSTFILE
               nohup $COMMAND stop -D "$DATADIR" -m f > $LOGSDIR/@iomsrv.webinfdsvrc.console.log.file.name@ 2>&1 &
         
               # give the server some time to stop before trying to remove the pid
               sleep 5
               if [ -f $PIDFILE ]; then
                  pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`
                  kill $pid
                  if [ $? -ne 0 ]; then
                     echo "@webinfdsvrc.error.not.stopped.unknown@ (pid: $pid)"
                  else
                     echo "@script.stopped.msg@"
                  fi
               else
                  echo "@script.stopped.msg@"
                  exit 0
               fi
               
            else #  $HOSTFILE does not exist
#               echo "@webinfdsvrc.error.cannot.confirm.running@ (pid: $pid)"
               echo "   @webinfdsvrc.error.host.not.found@"

               # Stop server code here, nohup command above through the if [ -f $PIDFILE]; then  IF statement
               nohup $COMMAND stop -D "$DATADIR" -m f > $LOGSDIR/_webinfdsvrc_console.log 2>&1 &

               # give the server some time to stop before trying to remove the pid
               sleep 5
               if [ -f $PIDFILE ]; then
                  pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`
                  kill $pid
                  if [ $? -ne 0 ]; then
                     echo "@webinfdsvrc.error.not.stopped.unknown@ (pid: $pid)"
                  else
                     echo "@script.stopped.msg@"
                  fi
               else
                  echo "@script.stopped.msg@"
                  exit 0
               fi
            fi
         else
            echo "@webinfdsvrc.error.already.stopped@ @webinfdsvrc.error.pid.not.found@"
            exit 0
         fi
         ;;
         
   @server.command.status.option@ | -@server.command.status.option@)
         # Check for already running instances of PostgreSQL
         if [ -f $PIDFILE ]; then
            pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`

            # Check what host instantiated PostgreSQL
            if [ -f $HOSTFILE ]; then
               pip=`head -1 $HOSTFILE | sed -e 's/[[:space:]]*$//'`

               setCurrMachineIp

               # PostgreSQL was previously instantiated locally
               if [ $pip = $CURR_MACHINE_IP ]; then
                  kill -0 $pid > /dev/null 2>&1

                  if [ $? -eq 0 ]; then
                     echo "@script.started.msg@ (pid $pid)"
                     exit 0
                  else
                     echo "@script.stopped.msg@"
                  fi

               # PostgreSQL was previously instantiated remotely
               else
                  # If the PostgreSQL port on the remote machine is accepting connections it is running, else it most likely crashed
                  if ! [ -x "$(command -v timeout)" ] || ! [ -x "$(command -v bash)" ]; then
                     alternative_timeout 10 "cat < /dev/null > /dev/tcp/$pip/$PORT" >/dev/null
                  else
                     timeout 10 bash -c "cat < /dev/null > /dev/tcp/$pip/$PORT" 2>/dev/null
                  fi
                  
                  if [ $? = 0 ]; then
                     echo "@webinfdsvrc.error.remote.host@ (IP: $pip | pid: $pid)"
                     exit 0
                  else
                     echo "@script.stopped.msg@"
                  fi
               fi

            # PostgreSQL appears to have started but absences of HOST file means it can't be verified
            else
               echo "@webinfdsvrc.error.cannot.confirm.running@ (pid: $pid)"
               echo "   @webinfdsvrc.error.host.not.found@"
               exit 0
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
         
   remotestart | -remotestart)
         # Check for already running instances of postgres
         if [ -f $PIDFILE ]; then
            pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`

            # Check what host instantiated postgres
            if [ -f $HOSTFILE ]; then
               pip=`head -1 $HOSTFILE | sed -e 's/[[:space:]]*$//'`

               setCurrMachineIp

               # PostgreSQL was previously instantiated locally
               if [ $pip = $CURR_MACHINE_IP ]; then
                  kill -0 $pid > /dev/null 2>&1

                  if [ $? -eq 0 ]; then
                     echo "@script.already.running.msg@ (pid $pid)"
                     exit 0
                  else
                     rm $PIDFILE
                     rm $HOSTFILE
                  fi

               # PostgreSQL was previously instantiated remotely
               else
                  # If the PostgreSQL port on the remote machine is accepting connections it is running, else it most likely crashed
                  if ! [ -x "$(command -v timeout)" ] || ! [ -x "$(command -v bash)" ]; then
                     alternative_timeout 10 "cat < /dev/null > /dev/tcp/$pip/$PORT" >/dev/null
                  else
                     timeout 10 bash -c "cat < /dev/null > /dev/tcp/$pip/$PORT" 2>/dev/null
                  fi
                  
                  if [ $? = 0 ]; then
                     echo "@webinfdsvrc.error.remote.host@ (IP: $pip | pid: $pid)"
                     exit 0
                  fi
               fi

            # PostgreSQL appears to have started but absences of HOST file means it can't be verified
            else
               echo "@webinfdsvrc.error.cannot.confirm.running@ (pid: $pid)"
               echo "   @webinfdsvrc.error.host.not.found@"
               exit 0
            fi
         fi
         
         # Run server start function
         if [ $root -eq 1 ]; then
            su - $SERVERUSER -c "$CONFIGDIR/$SCRIPT start2_tag &"
            exit 0
         else
            $0 start2_tag
            exit 0
         fi
         ;;
         
   remotestop | -remotestop)
         cd $BINDIR
         LD_LIBRARY_PATH=@webinfdsvr.install.dir@/lib:$LD_LIBRARY_PATH
         LIBPATH=@webinfdsvr.install.dir@/lib:$LIBPATH
         export LD_LIBRARY_PATH
         export LIBPATH
   
         # Ensure server is running on this host
         if [ -f $PIDFILE ]; then
            pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`
            if [ -f $HOSTFILE ]; then
               pip=`head -1 $HOSTFILE | sed -e 's/[[:space:]]*$//'`

               setCurrMachineIp
               
               if [ $pip != $CURR_MACHINE_IP ]; then
                  # If the PostgreSQL port on the remote machine is accepting connections it is running, else it most likely crashed
                  if ! [ -x "$(command -v timeout)" ] || ! [ -x "$(command -v bash)" ]; then
                     alternative_timeout 10 "cat < /dev/null > /dev/tcp/$pip/$PORT" >/dev/null
                  else
                     timeout 10 bash -c "cat < /dev/null > /dev/tcp/$pip/$PORT" 2>/dev/null
                  fi
                  
                  if [ $? = 0 ]; then
                     echo "@webinfdsvrc.error.remote.host@ (IP: $pip | pid: $pid)"
                     echo "   @webinfdsvrc.error.not.stopped@ (host: $pip)"
                     exit 0
                  else
                     echo "@webinfdsvrc.error.already.stopped@"
                     exit 0
                  fi

               fi
               
               rm $HOSTFILE
               nohup $COMMAND stop -D "$DATADIR" -m f > $LOGSDIR/@iomsrv.webinfdsvrc.console.log.file.name@ 2>&1 &
         
               # give the server some time to stop before trying to remove the pid
               sleep 5
               if [ -f $PIDFILE ]; then
                  pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`
                  kill $pid
                  if [ $? -ne 0 ]; then  #TODO:  Why do this?  If this is not triggered, there is no message
                     echo "pid: $pid"
                  fi
               else
                  echo "@script.stopped.msg@"
                  exit 0
               fi
               
            else
               echo "@webinfdsvrc.error.cannot.confirm.running@ (pid: $pid)"
               echo "   @webinfdsvrc.error.host.not.found@"
               exit 0
            fi
         else
            echo "@webinfdsvrc.error.pid.not.found@"
            exit 0
         fi
         ;;
         
   remotestatus | -remotestatus)
         # Check for already running instances of PostgreSQL
         if [ -f $PIDFILE ]; then
            pid=`head -1 $PIDFILE | sed -e 's/[[:space:]]*$//'`

            # Check what host instantiated PostgreSQL
            if [ -f $HOSTFILE ]; then
               pip=`head -1 $HOSTFILE | sed -e 's/[[:space:]]*$//'`

               setCurrMachineIp

               # PostgreSQL was previously instantiated locally
               if [ $pip = $CURR_MACHINE_IP ]; then
                  kill -0 $pid > /dev/null 2>&1

                  if [ $? -eq 0 ]; then
                     echo "@script.started.msg@ (pid $pid)"
                     exit 0
                  else
                     echo "@script.stopped.msg@"
                  fi

               # PostgreSQL was previously instantiated remotely
               else
                  # If the PostgreSQL port on the remote machine is accepting connections it is running, else it most likely crashed
                  if ! [ -x "$(command -v timeout)" ] || ! [ -x "$(command -v bash)" ]; then
                     alternative_timeout 10 "cat < /dev/null > /dev/tcp/$pip/$PORT" >/dev/null
                  else
                     timeout 10 bash -c "cat < /dev/null > /dev/tcp/$pip/$PORT" 2>/dev/null
                  fi
                  
                  if [ $? = 0 ]; then
                     echo "@webinfdsvrc.error.remote.host@ (IP: $pip | pid: $pid)"
                     exit 0
                  else
                     echo "@script.stopped.msg@"
                  fi
               fi

            # PostgreSQL appears to have started but absences of HOST file means it can't be verified
            else
               echo "@webinfdsvrc.error.cannot.confirm.running@ (pid: $pid)"
               echo "   @webinfdsvrc.error.host.not.found@"
               exit 0
            fi
         else
            echo "@script.stopped.msg@"
         fi
         ;;
   *)
         echo "Usage: $SCRIPT {-}{@server.command.start.option@|@server.command.stop.option@|@server.command.status.option@|@server.command.restart.option@}"
         exit 1
esac

exit 0
