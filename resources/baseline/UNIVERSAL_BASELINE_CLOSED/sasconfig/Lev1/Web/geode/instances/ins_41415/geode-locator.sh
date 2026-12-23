#!/bin/sh

GF_JAVA=/opt/sas/sashome/SASPrivateJavaRuntimeEnvironment/9.4/jre/bin/java
export GF_JAVA

LOCATOR_HOME=/opt/sas/sasconfig/Lev1/Web/geode
export LOCATOR_HOME

LOCATOR_PORT=41415
export LOCATOR_PORT

LOCATOR_HOST=sasserver01.engage.sas.com
export LOCATOR_HOST

LOCATOR_INSTANCE_HOME=$LOCATOR_HOME/instances/ins_$LOCATOR_PORT
export LOCATOR_INSTANCE_HOME

LOCATORS=sasserver01.engage.sas.com[41415]
export LOCATORS


USE_IPV4_STACK=false
USE_IPv6_ADDRESS=false
export USE_IPV4_STACK
export USE_IPv6_ADDRESS

START_SCRIPT=$LOCATOR_INSTANCE_HOME/geode-start-locator-sas.sh
GEODE_SCRIPT=$LOCATOR_HOME/bin/geode-sas
if [ "`uname -s`" = OS/390 ];
then
    START_SCRIPT=$LOCATOR_INSTANCE_HOME/geode-start-locator-sas-zos.sh
    GEODE_SCRIPT=$LOCATOR_HOME/bin/geode-sas-zos
fi

case "$1" in
        start)
        	echo "Starting Geode locator..."
        	"$START_SCRIPT"
            echo
            echo "Geode locator started"
            ;;
        stop)
        	echo "Stopping Geode locator..."
            "$GEODE_SCRIPT" stop --dir=$LOCATOR_INSTANCE_HOME
            echo
            echo "Geode locator stopped"
            ;;
        status)
            "$GEODE_SCRIPT" status --dir=$LOCATOR_INSTANCE_HOME
            ;;
        restart)
        	echo "Stopping Geode locator..."
            "$GEODE_SCRIPT" stop --dir=$LOCATOR_INSTANCE_HOME
            echo
            sleep 5
            echo "Geode locator stopped."
            echo "Starting Geode locator..."
            "$START_SCRIPT"
            echo
            echo "Geode locator started"
            ;;
        *)
            echo $"Usage: $0 {start|stop|restart|status}"
            exit 1
esac

echo
