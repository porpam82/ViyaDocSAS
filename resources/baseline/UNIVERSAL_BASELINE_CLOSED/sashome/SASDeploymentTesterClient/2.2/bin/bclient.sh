#!/bin/sh

# ****************************************************************** 
#  Copyright (c) 2008, SAS Institute Inc., Cary, NC USA
#  ---All Rights Reserved.
# ******************************************************************

INSTALL_ROOT=@dpro.config.dir@
JAVACOMMAND=@java.jre.command@
VJR_ROOT=@vjr.install.dir@/eclipse
LAUNCHER_JAR=$VJR_ROOT/plugins/sas.launcher.jar

# Save current directory
cwd=`pwd`

#Set Deployment Tester specific properties
PROPS=
#PROPS="$PROPS -Dcom.sas.dpro.prodInstallsFile=/my/prodinstalls.config"

# Set properties to use SAS custom class loader
PROPS="$PROPS -Djava.system.class.loader=com.sas.app.AppClassLoader"
PROPS="$PROPS -Dsas.app.launch.picklist=$INSTALL_ROOT/picklist"
PROPS="$PROPS -Dsas.app.repository.path=$VJR_ROOT"
PROPS="$PROPS -Dsas.app.class.dirs=$INSTALL_ROOT/lib"
PROPS="$PROPS -Dsas.ext.config=@sas.home.dir@/sas.java.ext.config"
PROPS="$PROPS -classpath $LAUNCHER_JAR"

# Run the batch client
cd $INSTALL_ROOT
_BPX_SHAREAS=NO ${JAVACOMMAND} $PROPS com.sas.dpro.bclient.BatchClient "$@"
RC=$?
cd $cwd
exit $RC
