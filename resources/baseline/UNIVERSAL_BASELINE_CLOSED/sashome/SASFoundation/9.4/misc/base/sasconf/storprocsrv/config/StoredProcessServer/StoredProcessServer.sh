#!/bin/sh -p
#
# storedprocessserver.sh
#
# This script invokes sas with the default configuration for this
# application server. It changes directories so that sas is invoked
# from the root directory of this application server.
#

# Uncomment the set -x to run in debug mode
# set -x

# Source appserver_env
. `dirname $0`/../appservercontext_env.sh

CONFIGDIR=$APPSERVER_ROOT/@iomsrv.storprocsrv.config.dir.name@
LOGSDIR=@storprocsrv.logs.dir@
CMD_OPTIONS="@iomsrv.storprocsrv.command.options@"

# Source usermods file
. $CONFIGDIR/@iomsrv.storprocsrv.usermods.script.name@

# Set config file path
SASCFGPATH="$APPSERVER_ROOT/@iomsrv.storprocsrv.config.file.name@, $APPSERVER_ROOT/@iomsrv.storprocsrv.config.usermods.file.name@, $CONFIGDIR/@iomsrv.storprocsrv.config.file.name@, $CONFIGDIR/@iomsrv.storprocsrv.config.usermods.file.name@"
export SASCFGPATH

Quoteme() {
   if [ $# -gt 1 ]; then
      quoteme="\"$*\""
   else
      quoteme=$1
   fi
}

cmd="$SAS_COMMAND $CMD_OPTIONS $USERMODS_OPTIONS "

for arg in "$@" ; do
   Quoteme $arg
   tmp="$quoteme"
   cmd="$cmd $tmp"
done

eval exec $cmd
