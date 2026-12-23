#!/bin/ksh -p
############################################################################
#
#
# This file is used to define local environment variables that are useds
# with SAS.  These values will override the default values in sasenv.
# User modifications made to this file will NOT be overwritten by the SAS
# installation program as the system default values file are.
#
# !Important Note:
#
#    Please make sure that this file does not replace the LD_LIBRARY_PATH 
#    environment variable. If you need additional paths, make sure you
#    append or prepend the path to the existing  LD_LIBRARY_PATH .
#
#    Redefining the LD_LIBRARY_PATH completely will cause Java to stop working.
#
#    The example below shows a correct way to append to the LD_LIBRARY_PATH. 
#
#    LD_LIBRARY_PATH=${LD_LIBRARY_PATH}:/usr/local/product/lib
#    export LD_LIBRARY_PATH
#
#
############################################################################
# This file is sourced by the sasenv script in !SASROOT/bin
############################################################################






############################################################################
# End of sasenv_local
############################################################################


