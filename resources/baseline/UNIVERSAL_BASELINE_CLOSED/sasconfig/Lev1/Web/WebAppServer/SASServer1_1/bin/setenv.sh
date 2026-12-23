#!/bin/sh
# Edit this file to set custom options
# Tomcat accepts two parameters JAVA_OPTS and CATALINA_OPTS
# JAVA_OPTS are used during START/STOP/RUN
# CATALINA_OPTS are used during START/RUN

CATALINA_HOME=/opt/sas/sashome/SASWebApplicationServer/9.4/apache-tomcat-10.1.35
CATALINA_BASE=/opt/sas/sasconfig/Lev1/Web/WebAppServer/SASServer1_1
CATALINA_PID="$CATALINA_BASE/logs/tcserver.pid"
CATALINA_OUT="$CATALINA_BASE/logs/catalina.out"
JRE_HOME=/opt/sas/sashome/SASPrivateJavaRuntimeEnvironment/9.4/jre
JAVA_HOME=/opt/sas/sashome/SASPrivateJavaRuntimeEnvironment/9.4/jre
AGENT_PATHS=""
JAVA_AGENTS=""
JAVA_LIBRARY_PATH=""
JVM_OPTS="-Xss256k -Xms1024m -Xmx4096m -XX:+UseG1GC -XX:MaxGCPauseMillis=500 -XX:+DisableExplicitGC -XX:ReservedCodeCacheSize=96m -Djava.awt.headless=true -Dcom.sas.services.logging.disableRemoteList=true -Dcom.sas.services.logging.disableRemoteLogging=true -Dcom.sas.log.config.ignoreContextClassLoader=true -Dsas.jms.authentication.decorator=false -Dspring.security.strategy=MODE_INHERITABLETHREADLOCAL '-Djdk.serialFilter=!org.apache.commons.beanutils.BeanComparator;!org.springframework.transaction.jta.JtaTransactionManager' -Dcom.sas.log.config.url=file:////opt/sas/sasconfig/Lev1/Web/Common/LogConfig -Dmulticast_udp_ip_ttl=0 -Djava.net.preferIPv4Stack=false -Djava.net.preferIPv6Addresses=false -Dmulticast.address=239.17.0.1 -Dmulticast.port=8561 -Dsas.scs.host=sasserver02.engage.sas.com -Dsas.scs.repository.dir=/opt/sas/sasconfig/Lev1/AppData/SASContentServer/Repository -Dcom.sas.server.isclustered=false -Dsas.scs.svc.host=sasserver02.engage.sas.com -Dsas.scs.svc.port=7980 -Dsas.scs.svc.scheme=http -Dsas.scs.scheme=http -Dsas.auto.publish.protocol=http -Dsas.scs.cas.host=sasserver02.engage.sas.com -Dsas.scs.cas.port=7980 -Dsas.scs.cas.scheme=http -Dsas.container.identifier=vfabrictcsvr -Dsas.cache.locators=sasserver01.engage.sas.com[41415],sasserver02.engage.sas.com[41415] -Dgemfire.conserve-sockets=false -Dspring.profiles.active=locators -Dsas.ttfontsvert.install.dir=/opt/sas/sashome/ReportFontsforClients/9.4 -Dsas.scs.port=8080 -Dnet.sf.ehcache.skipUpdateCheck=true -Dorg.terracotta.quartz.skipUpdateCheck=true -Dsas.auto.publish.host=sasserver02.engage.sas.com -Dsas.auto.publish.port=8080 -Dsas.appserver.instance.id=SASServer1_1_sasserver02.engage.sas.com -Dconfig.lev.web.appserver.logs.dir=/opt/sas/sasconfig/Lev1/Web/Logs/SASServer1_1 -Djava.security.auth.login.config=/opt/sas/sasconfig/Lev1/Web/WebAppServer/SASServer1_1/conf/jaas.config -Dsas.metadata.use.cluster.properties=true -Dsas.deploy.dir=/opt/sas/sasconfig/Lev1/Web/WebAppServer/SASServer1_1/sas_webapps -Dorg.apache.activemq.SERIALIZABLE_PACKAGES=java.lang,java.util,java.net,java.sql,java.math,org.apache.activemq,org.fusesource.hawtbuf,org.springframework.remoting,org.springframework.security,com.thoughtworks.xstream.mapper,com.sas,org.apache.commons.logging,org.jasig.cas.client.validation,org.jasig.cas.client.authentication,org.jasig.cas.client.proxy -Dsas.deployment.agent.client.config=/opt/sas/sashome/SASRemoteDeploymentAgentClient/2.1/config/deployagtclt.properties -Dsas.app.repository.path=/opt/sas/sashome/SASVersionedJarRepository/eclipse"
JAVA_OPTS="$JVM_OPTS $AGENT_PATHS $JAVA_AGENTS $JAVA_LIBRARY_PATH"
CLASSPATH="$CATALINA_BASE/log4j2/lib/*:$CATALINA_BASE/log4j2/conf:$CATALINA_BASE/lib:$CATALINA_BASE/conf:$JRE_HOME/../lib/tools.jar"

LOGGING_CONFIG="-Dnop"
