#!/bin/ksh -p
#
# schedulingserver.sh
#
# Script for managing the OS Scheduling Server
#

# Uncomment the set -x to run in debug mode
# set -x

# Source appserver_env
. "`dirname \"$0\"`/../level_env.sh"

CONFIGDIR="$LEVEL_ROOT"/'@iomsrv.ossrvsched.control.dir.name@'

# Source usermods file
. "$CONFIGDIR"/'@iomsrv.ossrvsched.usermods.script.name@'

# Set config file path
SASCFGPATH="@sas.config.file@, $CONFIGDIR/@iomsrv.ossrvsched.config.file.name@, @ossrvsched.config.usermods.file@"
export SASCFGPATH

exec "$SAS_COMMAND" "$@" "${USERMODS_OPTIONS[@]}"
