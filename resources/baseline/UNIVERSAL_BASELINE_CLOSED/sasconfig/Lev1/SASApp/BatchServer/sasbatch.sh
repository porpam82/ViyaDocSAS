#!/bin/ksh -p
#
# sasbatch.sh
#
# Script for managing the SAS DATA Step Batch Server
#

# Uncomment the set -x to run in debug mode
# set -x

# Clear METAUSER and METAPASS to prevent trying to use them as a one-time password, which would fail 
unset METAUSER
unset METAPASS

# Source appserver_env
parentpath='/opt/sas/sasconfig/Lev1/SASApp'
. "$parentpath/appservercontext_env.sh"

CONFIGDIR="$APPSERVER_ROOT"/'BatchServer'

# Source usermods file
. "$CONFIGDIR"/'sasbatch_usermods.sh'

# Set config file path
SASCFGPATH="/opt/sas/sasconfig/Lev1/SASApp/sasv9.cfg, /opt/sas/sasconfig/Lev1/SASApp/sasv9_usermods.cfg, /opt/sas/sasconfig/Lev1/SASApp/BatchServer/sasv9.cfg, /opt/sas/sasconfig/Lev1/SASApp/BatchServer/sasv9_usermods.cfg"
export SASCFGPATH

exec "$SAS_COMMAND" -noxcmd -lrecl 32767 "$@" "${USERMODS_OPTIONS[@]}"
# Add this code to capture exit=1 (SAS warning) and make it exit=0
# Comment out exec line above and uncomment the code below to allow the return code to be captured
#"$SAS_COMMAND" -noxcmd -lrecl 32767 "$@" "${USERMODS_OPTIONS[@]}"
#rc=$?
#if [ $rc -eq 1 ]; then
#  rc=0
#fi
#exit $rc
