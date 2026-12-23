#!/bin/csh -f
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
# This file is for debug purposed to be sourced by a csh user
#
############################################################################
#
# PLEASE NOTE: This file is GENERATED  DO NOT EDIT. 
#
############################################################################


if ( ${?SAS_INSTALL_ROOT} == "0" ) then
echo "ERROR: SAS_INSTALL_ROOT must be set"
else


unsetenv JAVA_HOME

if ( ${?SAS_JAVA_HOME} == "1" ) then
      if ((-f ${SAS_JAVA_HOME}/bin/java) && (-d ${SAS_JAVA_HOME}/lib/server)) then
        setenv JAVA_HOME ${SAS_JAVA_HOME}
      endif
endif

if ( ${?JAVA_HOME} == "0" ) then
setenv JAVA_HOME /opt/sas/sashome/SASPrivateJavaRuntimeEnvironment/9.4/jre 
endif



if ( ${?LD_LIBRARY_PATH} == "1" ) then
  setenv LD_LIBRARY_PATH $JAVA_HOME/lib/server:$JAVA_HOME/lib:${SAS_INSTALL_ROOT}/sasexe:$LD_LIBRARY_PATH
else
  setenv LD_LIBRARY_PATH $JAVA_HOME/lib/server:$JAVA_HOME/lib:${SAS_INSTALL_ROOT}/sasexe
endif

#SN    setenv LD_LIBRARY_PATH @SNOWFLAKE_DRIVERS@:$LD_LIBRARY_PATH

     setenv LD_LIBRARY_PATH /opt/sas/sashome/SASODBCDriversfortheWebInfrastructurePlatformDataServer/9.4/Driver:$LD_LIBRARY_PATH




   setenv J2D_UISCALE 1
   



   if ( -f /opt/sas/sashome/Secure/bin/secureenv.csh ) then
      source /opt/sas/sashome/Secure/bin/secureenv.csh
   endif


   if ( -f ${SAS_INSTALL_ROOT}/bin/sasenv_local.csh ) then
      source ${SAS_INSTALL_ROOT}/bin/sasenv_local.csh
   endif




endif

