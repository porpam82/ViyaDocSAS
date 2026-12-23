#!/bin/sh -p
#
# workspaceserver.sh
#
# This script invokes sas with the default configuration for this
# application server. It changes directories so that sas is invoked
# from the root directory of this application server.
#

# Uncomment the set -x to run in debug mode
# set -x

# Source appserver_env
. `dirname $0`/../appservercontext_env.sh

CONFIGDIR=$APPSERVER_ROOT/@iomsrv.workspacesrv.config.dir.name@

# Re-enable SPNEGO access for workspace server 
TKSECURE_USE_SPNEGO=true
export TKSECURE_USE_SPNEGO

# Source usermods file
. $CONFIGDIR/@iomsrv.workspacesrv.usermods.script.name@

# Set config file path
SASCFGPATH="$APPSERVER_ROOT/@iomsrv.workspacesrv.config.file.name@, $APPSERVER_ROOT/@iomsrv.workspacesrv.config.usermods.file.name@, $CONFIGDIR/@iomsrv.workspacesrv.config.file.name@, $CONFIGDIR/@iomsrv.workspacesrv.config.usermods.file.name@"
export SASCFGPATH

Quoteme() {
   if [ $# -gt 1 ]; then
      quoteme="\"$*\""
   else
      quoteme=$1
   fi
}

cmd="$SAS_COMMAND $USERMODS_OPTIONS "

for arg in "$@" ; do
   Quoteme $arg
   tmp="$quoteme"
   cmd="$cmd $tmp"
done

eval exec $cmd 
