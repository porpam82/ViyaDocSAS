#!/bin/ksh -p
############################################################################
#
#
# This file is created/updated by the SAS Installer and should NOT be modified.
# Local environmental variable settings should be placed into the
# sasenv_local.csh file also found in this directory.
#
#
# This file is used to define environment variables that are used
# with SAS.  Some environment variables may be pre-defined,
# while some may be commented placeholders.
#
############################################################################
#
# This file is for debug purposed to be sourced by a ksh user
#
############################################################################
#
# PLEASE NOTE: This file is GENERATED  DO NOT EDIT. 
#
############################################################################


if [[ "$SAS_INSTALL_ROOT" = "" ]] then
echo "ERROR: SAS_INSTALL_ROOT must be set"
else


JAVA_HOME=""

if [[ "$SAS_JAVA_HOME" != "" ]] then
      if [[ -f ${SAS_JAVA_HOME}/bin/java && -d ${SAS_JAVA_HOME}/lib/server ]] then
        JAVA_HOME=${SAS_JAVA_HOME}
      fi
fi

if [[ "$JAVA_HOME" = "" ]] then
JAVA_HOME=/opt/sas/sashome/SASPrivateJavaRuntimeEnvironment/9.4/jre
fi

export JAVA_HOME

if [[ "$LD_LIBRARY_PATH" != "" ]] then
  LD_LIBRARY_PATH=$JAVA_HOME/lib/server:$JAVA_HOME/lib:${SAS_INSTALL_ROOT}/sasexe:$LD_LIBRARY_PATH
else
  LD_LIBRARY_PATH=$JAVA_HOME/lib/server:$JAVA_HOME/lib:${SAS_INSTALL_ROOT}/sasexe
fi

#SN    LD_LIBRARY_PATH=@SNOWFLAKE_DRIVERS@:$LD_LIBRARY_PATH

     LD_LIBRARY_PATH=/opt/sas/sashome/SASODBCDriversfortheWebInfrastructurePlatformDataServer/9.4/Driver:$LD_LIBRARY_PATH

export LD_LIBRARY_PATH


   J2D_UISCALE=1
   export J2D_UISCALE



   if [[ -f /opt/sas/sashome/Secure/bin/secureenv.ksh ]] then
      . /opt/sas/sashome/Secure/bin/secureenv.ksh
   fi


   if [[ -f ${SAS_INSTALL_ROOT}/bin/sasenv_local.ksh ]] then
      . ${SAS_INSTALL_ROOT}/bin/sasenv_local.ksh
   fi




fi

