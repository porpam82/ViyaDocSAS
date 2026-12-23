#!/bin/sh
##************************************************************
##
## script to handle a service for managing triggers for SASJFS
##
##************************************************************

action=$1

name="OSTriggerService"
script=`basename "$0"`
now=`date +%Y-%m-%d@%H:%M:%S`
install="@jfs.install.dir@"
config="-config @jfs.config.dir@"
# jmlurl would be: -jmsUrl tcp://<midtierhost>:61616
jmsurl=""
command="${install}/sasjfssrvc_console ${config} ${jmsurl}"
thisHost=`hostname`
log_filename="/tmp/${name}.${thisHost}.log"

##************************************************************
##
## Define the functions to be used
##
##************************************************************

##**********************************************************
## Start the Service
##**********************************************************
start_service()
{
  nohup $command -start > $log_filename 2>&1 &
  if [ $? -ne 0 ]; then
    echo "${now} ${script}: Service ${name} could not be started"
    exit 1
  else
    pid=$!
    echo "${now} ${script}: Service ${name} (pid $pid) is started"
    exit 0
  fi
}

##**********************************************************
## Restart the Service
##**********************************************************
restart_service()
{
  nohup $command -restart > $log_filename 2>&1 &
  if [ $? -ne 0 ]; then
    echo "${now} ${script}: Service ${name} could not be restarted"
    exit 1
  else
    pid=$!
    echo "${now} ${script}: Service ${name} (pid $pid) is restarted"
    exit 0
  fi
}

##**********************************************************
## Stop the Service
##**********************************************************
stop_service()
{
  nohup $command -stop > $log_filename 2>&1
  if [ $? -ne 0 ]; then
    echo "${now} ${script}: Service ${name} could not be stopped"
    exit 1
  else
    echo "${now} ${script}: Service ${name} has been stopped"
    exit 0
  fi
}

##**********************************************************
## Get the Service's status
##
##   status = 0, everything is OK
##   status > 0, error, try restarting
##**********************************************************
get_service_status()
{
  nohup $command -status > $log_filename 2>&1
  if [ $? -ne 0 ]; then
    echo "${now} ${script}: Service ${name} is stopped"
    exit 1
  else
    echo "${now} ${script}: Service ${name} is running"
    exit 0
  fi
}




##************************************************************
##
## Perform the requested action
##
##************************************************************
case $action in

  ##**********************************************************
  ## Start the Service
  ##**********************************************************
  start | -start)
    start_service
    ;;

  ##**********************************************************
  ## Stop the Service
  ##**********************************************************
  stop | -stop)
    stop_service
    ;;

  ##**********************************************************
  ## Get the service's status
  ##**********************************************************
  status | -status)
    get_service_status
    ;;

  ##**********************************************************
  ## Restart the service
  ##**********************************************************
  restart | -restart)
    echo "${now} ${script}: Service ${name} is being restarted"
    restart_service
    ;;

  ##**********************************************************
  ## Unknown option
  ##**********************************************************
  *)
    echo "Invalid option \"$1\""
    echo "Usage: $SCRIPT {-}{start|stop|status|restart}"
    exit 1
esac

exit 0