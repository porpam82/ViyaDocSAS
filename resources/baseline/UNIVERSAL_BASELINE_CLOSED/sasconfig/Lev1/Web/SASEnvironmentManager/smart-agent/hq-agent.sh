#!/usr/bin/env sh

# exit on error
set -e


#-----------------------------------------------------------------------------#
# Default values can be overridden by defining the following environment
# variables prior to running this script.
#-----------------------------------------------------------------------------#
APP_LONG_NAME="HQ Agent"
CLONED_BACKUP_EXTENSION="${CLONED_BACKUP_EXTENSION:-.orig}"
CLONED_EV_AGENT_CONTROL_SCRIPT="${CLONED_EV_AGENT_CONTROL_SCRIPT:-bin/hq-agent.sh}"
CLONED_EV_AGENT_DATA_DIRECTORY="${CLONED_EV_AGENT_DATA_DIRECTORY:-data}"
CLONED_EV_AGENT_DEPLOY_ROOT="${CLONED_EV_AGENT_DEPLOY_ROOT:-cloned_agents}"
CLONED_EV_AGENT_ID="${CLONED_EV_AGENT_ID:-agent-5.8.0-EE}"
CLONED_EV_AGENT_IP_PROPERTY="${CLONED_EV_AGENT_IP_PROPERTY:-agent.setup.agentIP}"
CLONED_EV_AGENT_PLUGINS_EXCLUDE_PROPERTY="${CLONED_EV_AGENT_PLUGINS_EXCLUDE_PROPERTY:-plugins.exclude}"
CLONED_EV_AGENT_LOG_DIRECTORY="${CLONED_EV_AGENT_LOG_DIRECTORY:-log}"
CLONED_EV_AGENT_PROPERTY_FILE="${CLONED_EV_AGENT_PROPERTY_FILE:-conf/agent.properties}"
CLONED_EV_AGENT_SAS_PROPERTY_FILE="${CLONED_EV_AGENT_SAS_PROPERTY_FILE:-conf/sas.properties}"

CURRENT_PATH=`pwd`
HOST_NAME=`hostname`
EV_PATH=$(dirname "$CURRENT_PATH")
TARGET_PATH=$EV_PATH/cloned_agents/$HOST_NAME
THIS_CLONED_AGENT=$TARGET_PATH/$CLONED_EV_AGENT_ID


# print a usage statement to stdout
print_usage() {
  echo "Usage: $0 { start | start ALIAS | stop | stop ALIAS | restart | restart ALIAS | status | status ALIAS | delete | delete ALIAS | change OLDNAME | change OLDNAME ALIAS }"
}

# clone a node agent
clone_agent(){
	target_host_name=""
	target_host_path=""
	target_agent_path=""
	
	if [ -z "$1" ];then
		target_host_name=$HOST_NAME
		target_host_path=$TARGET_PATH
		target_agent_path=$THIS_CLONED_AGENT
	else
		target_host_name=$1
		target_host_path=$EV_PATH/cloned_agents/$1
		target_agent_path=$EV_PATH/cloned_agents/$1/$CLONED_EV_AGENT_ID
	fi
	echo "Cloning a new $APP_LONG_NAME for host $target_host_name.."
	mkdir -p $target_host_path
	cp -r $EV_PATH/$CLONED_EV_AGENT_ID $target_agent_path
	cp $CURRENT_PATH/*.properties $target_agent_path/conf
	rm -f $target_agent_path/wrapper/hq-agent.pid
	rm -rf $target_agent_path/data
	rm -rf $target_agent_path/log
	rm -rf $target_agent_path/bundles/agent-5.8.0/pdk/lib
	mkdir $target_agent_path/data
	mkdir $target_agent_path/log
	ln -s $EV_PATH/$CLONED_EV_AGENT_ID/bundles/agent-5.8.0/pdk/lib $target_agent_path/bundles/agent-5.8.0/pdk/lib
	mv $target_agent_path/$CLONED_EV_AGENT_PROPERTY_FILE $target_agent_path/$CLONED_EV_AGENT_PROPERTY_FILE$CLONED_BACKUP_EXTENSION
	sed "s/^${CLONED_EV_AGENT_IP_PROPERTY}=.*/${CLONED_EV_AGENT_IP_PROPERTY}=$target_host_name/" $target_agent_path/$CLONED_EV_AGENT_PROPERTY_FILE$CLONED_BACKUP_EXTENSION > $target_agent_path/$CLONED_EV_AGENT_PROPERTY_FILE
	echo "Cloned a new $APP_LONG_NAME for host $target_host_name under the directory $target_agent_path."
}

# start node agent
start_agent(){
	target_agent_path=""
	if [ -z "$1" ];then
		target_agent_path=$THIS_CLONED_AGENT
	else
		target_agent_path=$EV_PATH/cloned_agents/$1/$CLONED_EV_AGENT_ID
	fi
	$target_agent_path/$CLONED_EV_AGENT_CONTROL_SCRIPT start
}

# stop node agent
stop_agent(){
	target_agent_path=""
	if [ -z "$1" ];then
		target_agent_path=$THIS_CLONED_AGENT
	else
		target_agent_path=$EV_PATH/cloned_agents/$1/$CLONED_EV_AGENT_ID
	fi
	$target_agent_path/$CLONED_EV_AGENT_CONTROL_SCRIPT stop
}

# restart node agent
restart_agent(){
	target_agent_path=""
	if [ -z "$1" ];then
		target_agent_path=$THIS_CLONED_AGENT
	else
		target_agent_path=$EV_PATH/cloned_agents/$1/$CLONED_EV_AGENT_ID
	fi
	$target_agent_path/$CLONED_EV_AGENT_CONTROL_SCRIPT restart
}

# check node agent status
check_status(){
	target_agent_path=""
	if [ -z "$1" ];then
		target_agent_path=$THIS_CLONED_AGENT
	else
		target_agent_path=$EV_PATH/cloned_agents/$1/$CLONED_EV_AGENT_ID
	fi
	$target_agent_path/$CLONED_EV_AGENT_CONTROL_SCRIPT status
}

# delete node agent
delete_agent(){
	target_host_name=""
	target_host_path=""
	target_agent_path=""	
	if [ -z "$1" ];then
		target_host_name=$HOST_NAME
		target_host_path=$TARGET_PATH
		target_agent_path=$THIS_CLONED_AGENT
	else
		target_host_name=$1
		target_host_path=$EV_PATH/cloned_agents/$1
		target_agent_path=$EV_PATH/cloned_agents/$1/$CLONED_EV_AGENT_ID
	fi
	$target_agent_path/$CLONED_EV_AGENT_CONTROL_SCRIPT stop
	rm -rf $target_host_path
	echo "$APP_LONG_NAME for host $target_host_name was deleted."
}

# change node name
change_nodename(){
  old_agent=$EV_PATH/cloned_agents/$1
  if [ ! -d "$old_agent" ];then
    echo "$APP_LONG_NAME of node $1 does not exist."
  else	
    $old_agent/$CLONED_EV_AGENT_ID/$CLONED_EV_AGENT_CONTROL_SCRIPT stop
    rm -rf $old_agent
    echo "Removed old $APP_LONG_NAME for host $1"
    clone_agent "$2"
    start_agent "$2"
  fi
}

case "$1" in

    'start')
	    if [ -z "$2" ];then
			if [ ! -d "$THIS_CLONED_AGENT" ];then
			  clone_agent
			  start_agent
			else
			  start_agent
			fi			
		else
			if [ ! -d "$EV_PATH/cloned_agents/$2" ];then
			  clone_agent "$2"
			  start_agent "$2"
			else
			  start_agent "$2"
			fi		
		fi
        ;;

    'stop')
		if [ -z "$2" ];then
			if [ ! -d "$THIS_CLONED_AGENT" ];then
			  echo "$APP_LONG_NAME for host $HOST_NAME is not running."
			else
			  stop_agent
			fi
		else
			if [ ! -d "$EV_PATH/cloned_agents/$2" ];then
				echo "$APP_LONG_NAME for host $2 is not running."
			else
				stop_agent "$2"
			fi			
		fi
        ;;

    'restart')
		if [ -z "$2" ];then
			if [ ! -d "$THIS_CLONED_AGENT" ];then
			  clone_agent
			  start_agent
			else
			  restart_agent
			fi
		else
			if [ ! -d "$EV_PATH/cloned_agents/$2" ];then
				clone_agent "$2"
				start_agent "$2"
			else
				restart_agent "$2"
			fi
		fi
        ;;

    'status')
		if [ -z "$2" ];then
			if [ ! -d "$THIS_CLONED_AGENT" ];then
				echo "$APP_LONG_NAME for host $HOST_NAME is not running."
			else
				check_status
			fi
		else
			if [ ! -d "$EV_PATH/cloned_agents/$2" ];then
				echo "$APP_LONG_NAME for host $2 is not running."
			else
				check_status "$2"
			fi
		fi
        ;;

    'delete')
		if [ -z "$2" ];then
			if [ ! -d "$THIS_CLONED_AGENT" ];then
				echo "No $APP_LONG_NAME for host $HOST_NAME need to be deleted."
			else
				delete_agent
			fi
		else
			if [ ! -d "$EV_PATH/cloned_agents/$2" ];then
				echo "No $APP_LONG_NAME for host $2 need to be deleted."
			else
				delete_agent "$2"
			fi
		fi
        ;;

    'change')
		if [ -z "$2" ];then
			echo "Please provide the host name you need to change."
		else
			change_nodename "$2" "$3"
		fi
        ;;
    
    *)
        print_usage
			exit 1
        ;;
esac

exit 0
