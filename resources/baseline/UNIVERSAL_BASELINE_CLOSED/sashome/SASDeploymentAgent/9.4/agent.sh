#!/bin/sh
################################################################################
# Copyright (c) 2013-2025, SAS Institute Inc., Cary, NC, USA. All Rights Reserved.
################################################################################
LANG=C

load_data () {
   file=$1

   if [ "`uname`" = "OS/390" ] ; then
      line=`iconv -f utf-8 -t ibm-1047 "$file" | grep "^wrapper.java.command="`
   else
      line=`grep "^wrapper.java.command=" "$file"`
   fi

   set_vm "`get_property_value "$line"`"
}

get_property_key () {
   line=`echo $1 | tr -d '\15\32'`

   if [ "`echo $line | sed -n '/^[^=]*[^=]=.*$/ {p;}'`" ] ; then
      echo $line | sed 's/^\([^=]*[^=]\)=\(.*\)$/\1/'
   fi
}

get_property_value () {
   line=`echo $1 | tr -d '\15\32'`

   if [ "`echo $line | sed -n '/^[^=]*[^=]=.*$/ {p;}'`" ] ; then
      echo $line | sed 's/^\([^=]*[^=]\)=\(.*\)$/\2/'
   fi
}

install () {
   if [ "$1" = "" ] ; then
      echo destination required
      exit 1
   fi

   destination=$1

   shift
   if [ "$1" != "" ] ; then
      echo "unrecognized parameter ($1)"
      exit 1
   fi

   mkdir -p "`dirname "$destination"`" 1> /dev/null 2>&1
   cp -r "$agentdir" "$destination"
   chmod -R 0755 "$destination"

   exit 0
}

setjre () {
   if [ "$1" = "" ] ; then
      echo location required
      exit 1
   fi

   location=$1

   shift
   if [ "$1" != "" ] ; then
      echo "unrecognized parameter ($1)"
      exit 1
   fi

   set_vm "$location"

   exit 0
}

config_agent () {
   ask_vm

   cd "$agentdir"
#   launcher=`ls "plugins/"org.eclipse.equinox.launcher_*.jar`
   launcher=`echo jars/*.jar | sed 's/ /:/g'`
   "$vm" -cp "$launcher" com.sas.deployment.config.app.main.AgentConfigurationToolMain "$@"
   cd "$pwd"

   exit 0
}

set_vm () {
   input=$1

   if [ -d "$input" -a -f "$input/bin/java" ] ; then
      vm="$input/bin/java"
      cd "$agentdir"
#     launcher=`ls "plugins/"org.eclipse.equinox.launcher_*.jar`
      launcher=`echo jars/*.jar | sed 's/ /:/g'`
      "$vm" -cp "$launcher" com.sas.deployment.config.app.main.AgentConfigurationToolMain -setjre "$vm" 1> /dev/null 2>&1
      cd "$pwd"
      return
   fi

   if [ -f "$input" -a "`basename "$input"`" = "java" ] ; then
      vm="$input"
      cd "$agentdir"
#     launcher=`ls "plugins/"org.eclipse.equinox.launcher_*.jar`
      launcher=`echo jars/*.jar | sed 's/ /:/g'`
      "$vm" -cp "$launcher" com.sas.deployment.config.app.main.AgentConfigurationToolMain -setjre "$vm" 1> /dev/null 2>&1
      cd "$pwd"
      return
   fi
}

ask_vm () {
   if [ "$vm" = "" ] ; then
      echo
      echo 'Enter the path to an installed Java 1.6.'
      echo "To exit this utility, type 'Q' followed by the Enter key."
      echo
      echo '   For example:'
      echo '      /usr/bin/java'

      while [ "$vm" = "" ] ; do
         echo
         echo ">>>"
         read input

         if [ "$input" = "q" -o "$input" = "Q" ] ; then
            exit 1
         fi

         set_vm "$input"
      done
   fi
}

parse_mode () {
   case $1 in
      install)
         shift
         install "$@"
         ;;
      setjre)
         shift
         setjre "$@"
         ;;
      *)
         ;;
   esac

   config_agent "$@"
}

pwd="`pwd`"

agentdir="`dirname "$0"`"

load_data "$agentdir/config/wrapper.conf"

parse_mode "$@"

exit 0
