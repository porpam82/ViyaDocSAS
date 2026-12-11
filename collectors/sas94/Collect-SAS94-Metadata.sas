/*
  SAS 9.4 metadata evidence collector -- read-only, bounded, allowlisted.

  Run in a SAS session ALREADY connected to the intended Metadata Server.
  This program never supplies credentials or changes connection options.
  Visibility is limited to the current authenticated session's permissions.

  Set global macro variable SAS94_OUTPUT_DIR (environment fallback) to an
  EXISTING output parent. A unique metadata-<timestamp>-<UUID> child is used.
  Optional SAS94_METADATA_REPOSITORY (same precedence) is an EXPECTATION:
  it must exactly match the active METAREPOSITORY option or collection stops.
  It does not select or switch repositories. No repository is assumed.

  Example, after opening the correctly configured SAS session:
    %let SAS94_OUTPUT_DIR=C:\Temp\SAS94-Recolha;
    %let SAS94_METADATA_REPOSITORY=Foundation;
    %include "C:\Collectors\Collect-SAS94-Metadata.sas";

  Exported CSV: context, objects, selected attributes, association URIs,
  and status. No descriptions, logins, unrestricted property exports,
  raw TextStore content, or executable startup commands are exported.
  Selected product Notes are read into memory only to project allowlisted
  repository, logging and installation-report properties. Known navigation,
  upgrade and operational-search Notes are recorded as out of scope.
  Property.DefaultValue is requested ONLY for explicitly allowed names.

  Optional SAS94_EXTENDED_METADATA=1 adds public Person/AuthenticationDomain
  identities, IdentityGroup membership URIs and connection Domain URIs.
  Names and relationships are inventory, not effective permissions. The
  default remains the existing 18-type scope for existing callers. Neither
  mode requests Login objects, credential attributes or private user details.

  Association reference examples: SAS Technical Support Code, repository
  sascommunities/technical-support-code, usage/administration/sas-metadata-server:
  get_metadata_auth_domain_connections_s9.sas (TCPIPConnection.Domain),
  get_metadata_group_members_s9.sas (IdentityGroup.MemberIdentities).

  Bounds: all reported candidates/type; 20,000 distinct objects; 200 edges per
  association/object; 30,000 total edges; 300 seconds between API calls.
  An in-flight API call still uses the existing SAS connection timeout.
  A stopped/limited query is never reported as a complete repository export.
  Error returns are recorded numerically without exporting arbitrary server
  error messages. This is an inventory, not an effective-permissions audit.

  Source for API return codes: SAS Language Interfaces to Metadata,
  METADATA_GETNOBJ, METADATA_GETNASN, METADATA_GETATTR (SAS documentation).
*/

%macro sas94_collect_metadata;
  %local _s94m_saved _s94m_ready _s94m_dir _s94m_step_rc _s94m_data_error;
  %let _s94m_data_error=0;
  %let _s94m_saved=%sysfunc(getoption(source))
                   %sysfunc(getoption(source2))
                   %sysfunc(getoption(mprint))
                   %sysfunc(getoption(mlogic))
                   %sysfunc(getoption(symbolgen));
  options nosource nosource2 nomprint nomlogic nosymbolgen;
  %let _s94m_ready=0;

  data _null_;
    length root child output_dir $2048 folder $96 parent_ref check_ref $8;
    array refs[5] $8 _temporary_
      ('s94mctx' 's94mobj' 's94matt' 's94masn' 's94msts');
    array names[5] $40 _temporary_
      ('metadata-context.csv' 'metadata-objects.csv' 'metadata-attributes.csv'
       'metadata-associations.csv' 'metadata-status.csv');
    root='';
    if symexist('SAS94_OUTPUT_DIR') then root=symget('SAS94_OUTPUT_DIR');
    if missing(root) then root=sysget('SAS94_OUTPUT_DIR');
    if missing(root) then do;
      put 'ERROR: Set SAS94_OUTPUT_DIR to an existing output parent directory.';
      stop;
    end;
    if lengthn(root)>1800 then do;
      put 'ERROR: SAS94_OUTPUT_DIR is too long for this collector.';
      stop;
    end;
    do i=1 to dim(refs);
      if fileref(refs[i])<=0 then do;
        put 'ERROR: Collector fileref is already assigned: ' refs[i];
        stop;
      end;
    end;
    parent_ref='';
    rc=filename(parent_ref,strip(root));
    if rc ne 0 then do;
      put 'ERROR: Cannot assign the output parent directory.';
      stop;
    end;
    did=dopen(parent_ref);
    if did=0 then do;
      rc=filename(parent_ref);
      put 'ERROR: SAS94_OUTPUT_DIR must be an existing accessible directory.';
      stop;
    end;
    rc=dclose(did);
    rc=filename(parent_ref);
    folder=cats('metadata-',compress(put(datetime(),e8601dt19.),':-'),
                '-',compress(uuidgen(),'-'));
    child=catx('/',strip(root),strip(folder));
    check_ref='';
    rc=filename(check_ref,strip(child));
    if rc ne 0 then do;
      put 'ERROR: Cannot check the new output directory.';
      stop;
    end;
    did=dopen(check_ref);
    if did>0 then do;
      rc=dclose(did);
      rc=filename(check_ref);
      put 'ERROR: Unique output directory already exists; nothing overwritten.';
      stop;
    end;
    rc=filename(check_ref);
    output_dir=dcreate(strip(folder),strip(root));
    if missing(output_dir) then do;
      put 'ERROR: Cannot create a new metadata output directory.';
      stop;
    end;
    do i=1 to dim(refs);
      rc=filename(refs[i],catx('/',strip(output_dir),names[i]));
      if rc ne 0 then do;
        do j=1 to i;
          clear_rc=filename(refs[j]);
        end;
        put 'ERROR: Cannot assign metadata output files.';
        stop;
      end;
    end;
    call symputx('_s94m_dir',output_dir,'L');
    call symputx('_s94m_ready',1,'L');
  run;

  %if &_s94m_ready=0 %then %goto s94m_finish;

  /* Keep a readable failure status even if the inventory step cannot compile.
     A successful inventory step writes its own header and replaces this one. */
  data _null_;
    file s94msts encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,phase,query_type,uri,probe,return_code,status,detail';
  run;

  data _null_;
    length timestamp $32 host $256 source $512 context_key $48
           active_repository expected_repository metadata_server $512
           query_type $40 uri target_uri $256 query $256
           attribute $320 association $64 attribute_list association_list $1200
           value $4096 property_name $256 normalized_property $256
           phase $32 status $64 detail $512 probe_name $64 extended_flag $16;
    length repository_class $64 note_uri $256 note_text $32767
           note_line $4096 repository_key $256 note_name $512 note_role $128
           projection_status $64 command_candidate $4096 command_quote $1;
    length endpoint_authority $2048 endpoint_host endpoint_label $256
           endpoint_port_text $8 endpoint_percent_check $4096;
    array types[20] $32 _temporary_
      ('Machine' 'ServerContext' 'LogicalServer' 'ServerComponent'
       'SASClientConnection' 'TCPIPConnection' 'SASLibrary' 'Directory'
       'DatabaseSchema' 'DatabaseCatalog' 'IdentityGroup' 'RepositoryBase'
       'ServiceType' 'Tree' 'DeployedComponent' 'ServiceComponent' 'SoftwareComponent' 'Property'
       'Person' 'AuthenticationDomain');
    declare hash seen();
    hash_rc=seen.defineKey('uri');
    hash_rc=seen.defineDone();

    extended_flag='';
    if symexist('SAS94_EXTENDED_METADATA') then
      extended_flag=symget('SAS94_EXTENDED_METADATA');
    if missing(extended_flag) then extended_flag=sysget('SAS94_EXTENDED_METADATA');
    extended_metadata=(strip(extended_flag)='1');
    type_count=18+2*extended_metadata;

    started=datetime();
    max_objects=20000;
    max_per_association=200;
    max_edges=30000;
    max_seconds=300;
    objects=0;
    attributes=0;
    edges=0;
    api_calls=0;
    partial=0;
    connection_failed=0;
    timed_out=0;
    stop_requested=0;
    sensitive=prxparse('/(password|passwd|pwd|metapass|secret|token|credential|api[ _-]?key|private[ _-]?key)\s*(=|:|\s)|-----BEGIN .*PRIVATE KEY-----|\{sas00[1-9]\}|:\/\/[^\/\s]*@|jdbc:|[a-z][a-z0-9+.-]*:\/\/\S*[?#]/i');
    host=symget('SYSHOSTNAME');
    if missing(host) then host=sysget('COMPUTERNAME');
    if missing(host) then host=sysget('HOSTNAME');
    timestamp=put(started,e8601dt26.6);

    file s94mctx encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,source,key,value,status';
    file s94mobj encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,source,query_type,uri';
    file s94matt encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,source,query_type,uri,attribute,value,return_code,status';
    file s94masn encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,source,query_type,uri,association,target_uri';
    file s94msts encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,phase,query_type,uri,probe,return_code,status,detail';

    active_repository=getoption('METAREPOSITORY');
    metadata_server=getoption('METASERVER');
    expected_repository='';
    if symexist('SAS94_METADATA_REPOSITORY') then
      expected_repository=symget('SAS94_METADATA_REPOSITORY');
    if missing(expected_repository) then
      expected_repository=sysget('SAS94_METADATA_REPOSITORY');
    source='Active SAS connection options; credentials are never exported';
    context_key='METASERVER';
    value=metadata_server;
    link context_row;
    context_key='METAPORT';
    value=getoption('METAPORT');
    link context_row;
    context_key='METAREPOSITORY';
    value=active_repository;
    link context_row;
    context_key='METAPROTOCOL';
    value=getoption('METAPROTOCOL');
    link context_row;
    context_key='expected_repository';
    source='SAS94_METADATA_REPOSITORY macro variable/environment; guard only';
    value=expected_repository;
    link context_row;
    source='Collector scope';
    context_key='visibility';
    value='Objects visible to the current authenticated session in the active repository. No connection options are changed.';
    link context_row;
    context_key='timestamp_basis';
    value='SAS session local wall-clock time; no UTC conversion was inferred.';
    link context_row;
    context_key='limits';
    value=cats('candidates_per_type=reported_count; distinct_objects=',max_objects,
               '; edges_per_association_per_object=',max_per_association,
               '; total_edges=',max_edges,'; seconds_between_calls=',max_seconds);
    link context_row;
    if extended_metadata then do;
      context_key='extended_identity_scope';
      value='Public Person/AuthenticationDomain names and association URIs only; no logins, passwords, private attributes or effective permissions.';
      link context_row;
    end;

    phase='connection_guard';
    probe_name='active_metadata_connection';
    return_code=.;
    /* GETOPTION can retain surrounding quotes; keep raw context above and
       compare the repository values, not their option representation. */
    if missing(metadata_server) or missing(dequote(strip(active_repository))) then do;
      status='not_run_connection_not_configured';
      detail='METASERVER and METAREPOSITORY must be configured by the caller; no repository is assumed.';
      link status_row;
      stop;
    end;
    if not missing(dequote(strip(expected_repository))) and
       dequote(strip(expected_repository)) ne dequote(strip(active_repository)) then do;
      status='not_run_repository_mismatch';
      detail='Expected repository differs from the active repository. No metadata query was issued.';
      link status_row;
      stop;
    end;
    status='scope_verified';
    detail='Connection reachability and object visibility will be tested by read-only queries.';
    link status_row;

    do type_index=1 to type_count;
      if stop_requested then leave;
      query_type=types[type_index];
      query=cats('omsobj:',strip(query_type),"?@Id contains '.'");
      uri='';
      link check_budget;
      if stop_requested then leave;
      type_rc=metadata_getnobj(query,1,uri);
      api_calls+1;
      phase='type_query';
      probe_name=query_type;
      return_code=type_rc;
      detail='';
      if type_rc<=0 then do;
        link enumeration_status;
        link status_row;
        if type_rc=-1 then do;
          connection_failed=1;
          stop_requested=1;
        end;
        else if type_rc ne -3 then partial=1;
      end;
      else do;
        status='matched_visible_objects';
        detail=cats('Reported candidates (including subtypes): ',type_rc);
        link status_row;
        available=type_rc;
        do object_index=1 to available;
          link check_budget;
          if stop_requested then leave;
          if object_index>1 then do;
            uri='';
            type_rc=metadata_getnobj(query,object_index,uri);
            api_calls+1;
          end;
          if type_rc<=0 then do;
            phase='object_query';
            probe_name=query_type;
            return_code=type_rc;
            detail='Enumeration changed or failed after the initial count; the collection is partial.';
            link enumeration_status;
            link status_row;
            partial=1;
            if type_rc=-1 then do;
              connection_failed=1;
              stop_requested=1;
            end;
            leave;
          end;

          /* Parent types include subtypes. Export each URI only once. */
          hash_rc=seen.check();
          if hash_rc ne 0 then do;
            if objects>=max_objects then do;
              partial=1;
              stop_requested=1;
              phase='limit';
              probe_name='distinct_objects';
              return_code=objects;
              status='truncated_object_limit';
              detail='Distinct object limit reached; unvisited objects and types remain.';
              link status_row;
              leave;
            end;
            hash_rc=seen.add();
            objects+1;
            timestamp=put(datetime(),e8601dt26.6);
            source='METADATA_GETNOBJ; query types include subtypes';
            file s94mobj encoding='utf-8' dsd dlm=',' lrecl=32767;
            put timestamp host source query_type uri;

            attribute_list='Id Name PublicType MetadataCreated MetadataUpdated';
            association_list='';
            select (strip(query_type));
              when ('Machine')
                attribute_list=catx(' ',attribute_list,'DNSName HostName OSName MachineArchitecture');
              when ('ServerContext','LogicalServer','ServerComponent','SoftwareComponent','DeployedComponent','ServiceComponent') do;
                association_list='AssociatedMachine UsingComponents UsedByComponents DependentComponents DependsOnComponents SourceConnections Properties CustomizedProperties ServiceTypes SoftwareTrees InitProcesses';
                if query_type in ('SoftwareComponent','DeployedComponent','ServiceComponent') then
                  association_list=catx(' ',association_list,'ProviderConnections DescriptiveComponent DeployedComponents ImplementedObjects');
                if query_type in ('SoftwareComponent','LogicalServer','ServerComponent','DeployedComponent','ServiceComponent') then
                  attribute_list=catx(' ',attribute_list,'ClassIdentifier');
              end;
              when ('TCPIPConnection','SASClientConnection') do;
                attribute_list=catx(' ',attribute_list,'HostName Port Service RemoteAddress ApplicationProtocol CommunicationProtocol');
                association_list='SourceConnections AssociatedMachine Properties';
                if extended_metadata then association_list=catx(' ',association_list,'Domain');
              end;
              when ('SASLibrary') do;
                attribute_list=catx(' ',attribute_list,'Libref Engine IsPreassigned');
                association_list='DeployedComponents UsingPackages LibraryConnection Properties';
              end;
              when ('Directory')
                attribute_list=catx(' ',attribute_list,'DirectoryName IsRelative');
              when ('DatabaseSchema') do;
                attribute_list=catx(' ',attribute_list,'SchemaName');
                association_list='DataPackages';
              end;
              when ('DatabaseCatalog') association_list='DataPackages';
              when ('Property')
                attribute_list=catx(' ',attribute_list,'PropertyName SQLType IsRequired');
              when ('IdentityGroup') do;
                attribute_list=catx(' ',attribute_list,'Desc');
                if extended_metadata then association_list='MemberIdentities IdentityGroups';
              end;
              when ('Person') association_list='IdentityGroups';
              otherwise;
            end;

            property_name='';
            repository_class='';
            do attribute_index=1 to countw(attribute_list,' ');
              link check_budget;
              if stop_requested then leave;
              attribute=scan(attribute_list,attribute_index,' ');
              value='';
              projection_status='';
              attribute_rc=metadata_getattr(uri,attribute,value);
              api_calls+1;
              if attribute='ClassIdentifier' and attribute_rc=0 then repository_class=lowcase(value);
              if query_type='Property' and attribute_rc=0 then do;
                if attribute='Name' then property_name=value;
                if attribute='PropertyName' and not missing(value) then property_name=value;
              end;
              link attribute_row;
              if attribute_rc=-1 then do;
                connection_failed=1;
                stop_requested=1;
              end;
            end;
            if stop_requested then leave;

            if (query_type='SoftwareComponent' and repository_class='jps') or
               (query_type='SoftwareComponent' and repository_class='txainfretsrv') or
               (query_type='SoftwareComponent' and repository_class='webinfpltfm') or
               (query_type='LogicalServer' and repository_class='0217e202-b560-11db-ad91-001083ff6836') or
               (query_type='ServerComponent' and repository_class='iom spawner') or
               (query_type='ServerComponent' and repository_class='sasinfrastructuredata') or
               (query_type='LogicalServer' and repository_class='b379c9c1-89e0-4e72-ba43-6a416899b5dd') or
               (query_type='LogicalServer' and repository_class='620963ee-32bf-4128-bf5f-4b0df8ff90eb') or
               (query_type='LogicalServer' and repository_class='15931e31-667f-11d5-8804-00c04f35ac8c') or
               (query_type='LogicalServer' and repository_class='440196d4-90f0-11d0-9f41-00a024bb830c') or
               (query_type='SoftwareComponent' and not missing(repository_class)) or
               (query_type='ServiceComponent') then link repository_notes;
            if stop_requested then leave;

            if query_type='Property' then do;
              attribute='DefaultValue';
              value='';
              projection_status='';
              normalized_property=compress(lowcase(property_name),'_- .');
              /* Read only reviewed properties. Command values stay in memory
                 until reduced to a literal script path without arguments. */
              if normalized_property in
                 ('hostname','host','port','tcpport','metaport','serverport',
                  'configdir','configurationdirectory','workingdirectory','logdir','logext',
                  'outputdir','outdir','directory','loadbalancing','loadbalance',
                  'command','cmdline','sasroot','sashome','sasconfig','contextname','servertype','smpmode','install','path') or
                 (normalized_property='vaahpmcurl' and lowcase(property_name)='vaa.hpmc.url') then do;
                link check_budget;
                if stop_requested then leave;
                attribute_rc=metadata_getattr(uri,attribute,value);
                api_calls+1;
                if attribute_rc=0 and normalized_property in ('command','cmdline') then link launch_script_value;
                if attribute_rc=0 and normalized_property='vaahpmcurl' then link hpmc_url_value;
                link attribute_row;
                if attribute_rc=-1 then do;
                  connection_failed=1;
                  stop_requested=1;
                end;
              end;
              else do;
                attribute_rc=.;
                status='not_requested_property_not_allowlisted';
                source='Collector property allowlist';
                timestamp=put(datetime(),e8601dt26.6);
                file s94matt encoding='utf-8' dsd dlm=',' lrecl=32767;
                put timestamp host source query_type uri attribute value attribute_rc status;
              end;
            end;
            if stop_requested then leave;

            do association_index=1 to countw(association_list,' ');
              link check_budget;
              if stop_requested then leave;
              association=scan(association_list,association_index,' ');
              target_uri='';
              association_rc=metadata_getnasn(uri,association,1,target_uri);
              api_calls+1;
              phase='association_query';
              probe_name=association;
              return_code=association_rc;
              detail='';
              if association_rc<=0 then do;
                link enumeration_status;
                link status_row;
                if association_rc=-1 then do;
                  connection_failed=1;
                  stop_requested=1;
                end;
                else if association_rc ne -3 and association_rc ne -4 then partial=1;
              end;
              else do;
                association_count=association_rc;
                status='matched_visible_associations';
                detail=cats('Reported targets: ',association_count);
                link status_row;
                if association_count>max_per_association then do;
                  partial=1;
                  status='truncated_association_limit';
                  detail=cats('Only the first ',max_per_association,' targets can be exported.');
                  link status_row;
                end;
                do edge_index=1 to min(association_count,max_per_association);
                  link check_budget;
                  if stop_requested then leave;
                  if edges>=max_edges then do;
                    partial=1;
                    stop_requested=1;
                    phase='limit';
                    probe_name='total_edges';
                    return_code=edges;
                    status='truncated_total_edge_limit';
                    detail='Total edge limit reached; remaining associations and objects were not visited.';
                    link status_row;
                    leave;
                  end;
                  if edge_index>1 then do;
                    target_uri='';
                    association_rc=metadata_getnasn(uri,association,edge_index,target_uri);
                    api_calls+1;
                  end;
                  if association_rc<=0 then do;
                    partial=1;
                    phase='association_target';
                    probe_name=association;
                    return_code=association_rc;
                    detail='Enumeration changed or failed after the initial count.';
                    link enumeration_status;
                    link status_row;
                    if association_rc=-1 then do;
                      connection_failed=1;
                      stop_requested=1;
                    end;
                    leave;
                  end;
                  timestamp=put(datetime(),e8601dt26.6);
                  source='METADATA_GETNASN; target content is not fetched';
                  file s94masn encoding='utf-8' dsd dlm=',' lrecl=32767;
                  put timestamp host source query_type uri association target_uri;
                  edges+1;
                end;
              end;
            end;
          end;
        end;
      end;
    end;

    link check_budget;
    phase='summary';
    query_type='';
    uri='';
    probe_name='allowlisted_visible_inventory';
    return_code=0;
    if connection_failed then do;
      status='partial_connection_error';
      return_code=-1;
    end;
    else if timed_out then status='partial_time_budget';
    else if partial then status='partial_review_status_rows';
    else status='completed_allowlisted_queries_review_rows';
    detail=cats('objects=',objects,'; attribute_calls=',attributes,'; edges=',edges,
                '; metadata_calls=',api_calls,'; elapsed_seconds=',round(datetime()-started,0.01),
                '. Completion covers only allowed queries and currently visible metadata.');
    link status_row;
    stop;

  repository_notes:
    /* Read-only, bounded projection. Never PUT the raw buffer or arbitrary
       properties. Unparsed Java escapes/continuations are explicitly partial. */
    repository_paths=0;
    note_uri='';
    note_count=metadata_getnasn(uri,'Notes',1,note_uri);
    api_calls+1;
    phase='repository_notes'; probe_name='Notes'; return_code=note_count;
    if note_count<=0 then do;
      if note_count in (-4,0) then do;
        status='no_visible_notes';
        detail='No Notes association is visible to this session. This does not prove installation-wide absence or distinguish authorization; required report fields still need their own source.';
      end;
      else do;
        partial=1; status='partial_notes_not_available';
        detail='Notes enumeration failed or the owning object is unavailable; no absence claim.';
        if note_count=-1 then do; connection_failed=1; stop_requested=1; end;
      end;
      link status_row;
      return;
    end;
    if note_count>20 then do;
      partial=1; status='partial_note_limit'; detail='Only the first 20 Notes can be examined.';
      link status_row;
    end;
    do note_index=1 to min(note_count,20);
      link check_budget;
      if stop_requested then leave;
      note_uri='';
      note_rc=metadata_getnasn(uri,'Notes',note_index,note_uri); api_calls+1;
      note_text=''; note_name=''; note_role='';
      if note_rc>0 then do;
        link check_budget;
        if stop_requested then leave;
        note_name_rc=metadata_getattr(note_uri,'Name',note_name); api_calls+1;
        link check_budget;
        if stop_requested then leave;
        note_role_rc=metadata_getattr(note_uri,'TextRole',note_role); api_calls+1;
        /* These roles are navigation directives or an upgrade marker, not
           property sources. Do not fetch their stored content. */
        if note_role_rc=0 and note_role in ('HubDirective','UpgradeLevel') then do;
          phase='repository_notes'; probe_name='Note_role'; return_code=0;
          status='not_applicable_note_role';
          detail='Navigation or upgrade Note role is outside the selected configuration-property projection.';
          link status_row;
          continue;
        end;
        link check_budget;
        if stop_requested then leave;
        note_rc=metadata_getattr(note_uri,'StoredText',note_text); api_calls+1;
      end;
      /* SearchService Properties can hold a large operational index history.
         Match both its owner/name and its specific XML root; a differently
         shaped or unnamed long Note retains the truncation diagnostic. */
      if note_rc=0 and repository_class='searchsas' and note_name_rc=0 and
         note_name='SearchService Properties' and
         prxmatch('/^\s*(<\?xml[^?]*\?>\s*)?<searchStatusProperties(\s|>)/',note_text)>0 then do;
        phase='repository_notes'; probe_name='StoredText'; return_code=0;
        status='not_applicable_operational_search_history';
        detail='Search index status/history is outside installation configuration; no content exported.';
        link status_row;
        note_text='';
        continue;
      end;
      if note_rc ne 0 or lengthn(note_text)>=vlength(note_text) then do;
        partial=1; phase='repository_notes'; probe_name='StoredText'; return_code=note_rc;
        status='partial_note_unavailable_or_truncated'; detail='No content exported from this Note.';
        link status_row;
      end;
      else do;
        do note_number=1 to countw(note_text,'0A'x,'m');
          note_line=strip(scan(note_text,note_number,'0A'x,'m'));
          separator=index(note_line,'=');
          if separator<2 then continue;
          repository_key=strip(substr(note_line,1,separator-1));
          allowed_repository=(repository_class='svrbakupevm' and repository_key='svrbakupevm.shared.vault.dir') or
            (repository_class='webinfpltfm' and repository_key='iomsrv.httpserver.repository.dir') or
            (repository_class='0217e202-b560-11db-ad91-001083ff6836' and repository_key='iomsrv.metadatasrv.backup.dir') or
            (repository_class='bihpgrdc' and prxmatch('/^bihpgrdc\.autoload\.([A-Za-z0-9_-]+\.)*dir$/',strip(repository_key))>0);
          allowed_log=(repository_class='jps' and repository_key in ('services.rmi.console.log.file.name','services.rmi.log.file.name','services.rmi.wrapper.log.file.name')) or
            (repository_class='txainfretsrv' and repository_key in ('txainfretsrv.log.dir')) or
            (repository_class='webinfpltfm' and repository_key in ('webinfpltfm.jes.persistence.log.dir','iomsrv.httpserver.logs.dir')) or
            (repository_class='0217e202-b560-11db-ad91-001083ff6836' and repository_key in ('iomsrv.metadatasrv.journal.log.file','iomsrv.metadatasrv.log.file.name','iomsrv.metadatasrv.console.log.file.name')) or
            (repository_class='iom spawner' and repository_key in ('spawner.objectspawnr.log.file.name','spawner.objectspawnr.console.log.file.name')) or
            (repository_class='sasinfrastructuredata' and repository_key in ('iomsrv.webinfdsvrc.log.file.name','iomsrv.webinfdsvrc.console.log.file.name')) or
            (repository_class='b379c9c1-89e0-4e72-ba43-6a416899b5dd' and repository_key in ('iomsrv.ossrvsched.log.file.name')) or
            (repository_class='620963ee-32bf-4128-bf5f-4b0df8ff90eb' and repository_key in ('iomsrv.workspacpool.log.file.name')) or
            (repository_class='15931e31-667f-11d5-8804-00c04f35ac8c' and repository_key in ('iomsrv.storprocsrv.log.file.name')) or
            (repository_class='440196d4-90f0-11d0-9f41-00a024bb830c' and repository_key in ('iomsrv.workspacesrv.log.file.name'));
          /* Selected installation-report settings only. Never export raw Notes. */
          allowed_report=(query_type='SoftwareComponent') and (
            (repository_class='globalroot' and prxmatch('/^webappsrv\.[A-Za-z0-9_-]+\.server$/',strip(repository_key))>0) or
            (repository_class='webappsrv' and (repository_key in ('webappsrv.host','webappsrv.host.actual','webappsrv.web.dir') or
              prxmatch('/^webappsrv\.server[A-Za-z0-9_-]*\.(name|is_enabled|(http|https)\.port\.actual|protocol\.actual|jmx\.port)$/',strip(repository_key))>0)) or
            (repository_class='levdirroot' and repository_key in ('os.localhost.fqdn.host.name','config.lev.dir','config.lev.web.logs.dir','config.lev.logs.dir','config.lev.web.common.log_config.dir','oma.person.installer.login.userid')) or
            (repository_class='svrbakupevm' and repository_key in ('svrbakupevm.retention.period.days','svrbakupevm.shared.vault.dir','svrbakupevm.configobj.version')) or
            (repository_class='bihpgrdc' and repository_key in ('bihpgrdc.lasrserver.host','bihpgrdc.lasrserver.path','bihpgrdc.lasrserver.dataserver.type','bihpgrdc.lasrserver.dataserver.host','bihpgrdc.lasrserver.dataserver.port','bihpgrdc.lasrserver.port','bihpgrdc.lasrserver.name','bihpgrdc.public.lasrserver.name','bihpgrdc.hpmc.url','bihpgrdc.release.number','bihpgrdc.lasrserver.sigfiles.path')) or
            prxmatch('/^webapp\.[A-Za-z0-9_.-]+\.(legal\.name|software\.component\.name|url|contextroot)$/',strip(repository_key))>0 or
            (repository_class='vfabrchyperc' and repository_key='vfabrchyperc.server.url') or
            repository_key=cats(repository_class,'.software.component.name') or repository_key=cats(repository_class,'.configobj.version') or
            prxmatch('/^oma\.person\.[A-Za-z0-9_-]+\.login\.userid$/',strip(repository_key))>0 or
            prxmatch('/^oma\.group\.[A-Za-z0-9_-]+\.(display\.name|description)$/',strip(repository_key))>0);
          /* BEGIN GENERATED GROUP PROJECTION */
          allowed_report=allowed_report or (query_type='SoftwareComponent' and (
            prxmatch('/^oma\.(identitygroup\.[A-Za-z0-9_-]+\.group|group\.[A-Za-z0-9_-]+)\.(display\.name|name|description)$/',strip(repository_key))>0 or
            (repository_class='bihpgrdc' and repository_key in ('bihpgrdc.data.builder.group','bihpgrdc.data.admin.group')) or
            (repository_class='bisrvmid' and repository_key in ('vacommon.data.admin.group','vacommon.va.users.group','vacommon.data.builder.group'))));
          /* END GENERATED GROUP PROJECTION */
          /* BEGIN GENERATED ACCOUNT PROJECTION */
          allowed_report=allowed_report or (query_type in ('SoftwareComponent','ServerComponent','LogicalServer','ServiceComponent') and (
            (repository_class='15931e31-667f-11d5-8804-00c04f35ac8c' and repository_key in ('iomsrv.storprocsrv.gensrvusr.login.userid')) or
            (repository_class='440196d4-90f0-11d0-9f41-00a024bb830c' and repository_key in ('iomsrv.workspacesrv.gensrvusr.login.userid')) or
            (repository_class='620963ee-32bf-4128-bf5f-4b0df8ff90eb' and repository_key in ('iomsrv.workspacpool.gensrvusr.login.userid')) or
            (repository_class='bidbldmid' and repository_key in ('bidbldmid.dbms.userid')) or
            (repository_class='bisrvmid' and repository_key in ('webapp.bisrvmid.dbms.userid')) or
            (repository_class='evmkitevp' and repository_key in ('evmkitevp.db.userid')) or
            (repository_class='flexthemes' and repository_key in ('webapp.flexthemes.db.userid')) or
            (repository_class='hyperagntc' and repository_key in ('hyperagntc.admin.userid','hyperagntc.short.admin.userid')) or
            (repository_class='sasinfrastructuredata' and repository_key in ('aacmndbsvrc.dbms.admin.userid','dcmcomdsvrc.admin.userid','iomsrv.webinfdsvrc.userid')) or
            (repository_class='searchsas' and repository_key in ('searchsas.login.userid')) or
            (repository_class='vfabrcersvrc' and repository_key in ('vfabrcersvrc.response.user')) or
            (repository_class='vfabrchyperc' and repository_key in ('vfabrchyperc.dbms.admin.userid','vfabrchyperc.server.admin.userid','vfabrchyperc.server.database.user','vfabrchyperc.server.database.userid','vfabrchyperc.server.short.admin.userid')) or
            (repository_class='webappsrv' and repository_key in ('webappsrv.dbms.admin.userid','webappsrv.dbms.userid')) or
            (repository_class='webinfpltfm' and repository_key in ('dbms.biservmid.admin.userid','dbms.biservmid.userid')) or
            (not missing(repository_class) and (repository_key=cats(repository_class,'.dbms.userid') or repository_key=cats(repository_class,'.db.userid') or repository_key=cats(repository_class,'.dbms.admin.userid') or repository_key=cats(repository_class,'.login.userid') or repository_key=cats('webapp.',repository_class,'.dbms.userid') or repository_key=cats('webapp.',repository_class,'.db.userid') or repository_key=cats('webapp.',repository_class,'.dbms.admin.userid') or repository_key=cats('webapp.',repository_class,'.login.userid')))));
          /* END GENERATED ACCOUNT PROJECTION */
          /* BEGIN GENERATED PORT PROJECTION */
          allowed_report=allowed_report or (query_type in ('SoftwareComponent','ServerComponent','ServiceComponent') and (
            (repository_class='' and repository_key in ('server.dproserver.host','server.dproserver.port')) or
            (repository_class='bihpgrdc' and repository_key in ('bihpgrdc.autoload.server.port','bihpgrdc.lasrserver.host','bihpgrdc.lasrserver.port')) or
            (repository_class='globalroot' and repository_key in ('midtier.multicast.port','server.mailsrv.email.is_enabled','server.mailsrv.host','server.mailsrv.port','vfabrcersvrc.host','vfabrcersvrc.is_enabled','vfabrcersvrc.server.http.port','vfabrcersvrc.server.https.port','webappsrv.jms.server.host','webappsrv.jms.server.jmxport','webappsrv.jms.server.port')) or
            (repository_class='hyperagntc' and repository_key in ('hyperagntc.agent.setup.agentPort')) or
            (repository_class='iom spawner' and repository_key in ('spawner.objectspawnr.host','spawner.objectspawnr.portbank.port1','spawner.objectspawnr.portbank.port2','spawner.objectspawnr.portbank.port3')) or
            (repository_class='jps' and repository_key in ('services.rmi.host','services.rmi.port')) or
            (repository_class='sasinfrastructuredata' and repository_key in ('dcmcomdsvrc.host','dcmcomdsvrc.port','iomsrv.webinfdsvrc.host','iomsrv.webinfdsvrc.port','server.aacmndbsvrc.host','server.aacmndbsvrc.port')) or
            (repository_class='txainfretsrv' and repository_key in ('txainfretsrv.crawler.admin.port','txainfretsrv.index.builder.port','txainfretsrv.pipeline.server.admin.port','txainfretsrv.pipeline.server.port','txainfretsrv.pipeline.server.web.admin.port','txainfretsrv.proxy.server.admin.port','txainfretsrv.proxy.server.port','txainfretsrv.proxy.server.web.admin.port','txainfretsrv.qs.server.port','txainfretsrv.qs.server.udp.port','txainfretsrv.query.server.port','txainfretsrv.query.web.server.port','txainfretsrv.server.host','txainfretsrv.server.port')) or
            (repository_class='vfabrchyperc' and repository_key in ('vfabrchyperc.dbms.host','vfabrchyperc.server.database.server.port','vfabrchyperc.server.multicast.port','vfabrchyperc.server.webapp.port','vfabrchyperc.server.webapp.secure.port')) or
            (repository_class='wipschedsvcs' and repository_key in ('wipschedsvcs.cache.locator.host','wipschedsvcs.cache.locator.port')) or
            prxmatch('/^webapp\.[A-Za-z0-9_.-]+\.(port|host|protocol|is_enabled)$/',strip(repository_key))>0));
          /* END GENERATED PORT PROJECTION */
          if not allowed_repository and not allowed_log and not allowed_report then continue;
          if prxmatch('/password|passwd|pwd|metapass|secret|token|credential|private.?key/i',repository_key)>0 then continue;
          value=strip(substr(note_line,separator+1));
          value=compress(value,'0D'x);
          if allowed_log then attribute=cats('LogLocation:',repository_key);
          else if allowed_repository then attribute=cats('RepositoryPath:',repository_key);
          else attribute=cats('ReportProperty:',repository_key);
          /* A successfully read explicitly empty optional common-vault property
             is configuration evidence. Missing/inaccessible Notes never reach
             this branch. Preserve it separately from repository-path values. */
          if repository_class='svrbakupevm' and repository_key='svrbakupevm.shared.vault.dir' and
             missing(value) and lengthn(note_line)<vlength(note_line) then do;
            attribute=cats('ReportProperty:',repository_key); status='ok';
          end;
          else if lengthn(note_line)>=vlength(note_line) or lengthn(attribute)>=vlength(attribute) or
             (allowed_repository and (substr(value,1,1) ne '/' or indexc(value,'\$@'))) or
             (allowed_report and (indexc(value,'\$') or prxmatch('/^[@].*[@]$/',value)>0)) or
             index(value,'..') or index(value,'$(') or index(value,'`') or
             prxmatch('/[[:cntrl:]]/',value)>0 then do;
            partial=1; value=''; status='omitted_unsupported_repository_path';
          end;
          else link safe_value;
          if status ne 'ok' then partial=1;
          else repository_paths+1;
          timestamp=put(datetime(),e8601dt26.6);
          source=cats('METADATA_GETATTR ',strip(note_uri),' StoredText; property_line=',note_number);
          attribute_rc=0;
          file s94matt encoding='utf-8' dsd dlm=',' lrecl=32767;
          put timestamp host source query_type uri attribute value attribute_rc status;
        end;
      end;
      note_text=''; note_line=''; value='';
    end;
    if repository_paths=0 then do;
      phase='repository_notes'; probe_name='selected_note_properties'; return_code=0;
      status='completed_no_allowlisted_note_properties';
      detail='No allowlisted installation property was selected from visible Notes. Read/parse failures, if any, remain separate partial statuses; this is not proof that the component lacks configuration.';
      link status_row;
    end;
    return;

  launch_script_value:
    /* A recorded command is never executed. Retain only its first absolute
       shell-script token; all arguments remain private and are discarded. */
    if missing(value) then return;
    if lengthn(value)>=vlength(value) then do;
      value=''; projection_status='omitted_possible_truncation'; partial=1;
      return;
    end;
    value=strip(value); command_candidate=''; command_quote=substr(value,1,1);
    if command_quote in ("'",'"') then do;
      command_end=index(substr(value,2),command_quote);
      if command_end>1 then do;
        command_candidate=substr(value,2,command_end-1);
        if lengthn(value)>command_end+1 and substr(value,command_end+2,1) not in (' ','09'x) then command_candidate='';
      end;
    end;
    else command_candidate=scan(value,1,'2009'x);
    if substr(command_candidate,1,1) ne '/' or
       prxmatch('/\.sh$/',strip(command_candidate))=0 or
       prxmatch('/[\\\x24\x60;&|<>()\x22\x27[:cntrl:]]|(^|\/)\.\.(\/|$)|\.sh\s/',strip(command_candidate))>0 then do;
      value=''; projection_status='omitted_unsupported_launch_command';
    end;
    else value=strip(command_candidate);
    command_candidate=''; command_quote='';
    return;

  hpmc_url_value:
    /* Read only this reviewed Property default. A declaration is not an
       owning component, an effective endpoint or a request to contact it. */
    if missing(value) then return;
    endpoint_invalid=(lengthn(value)>2048 or
      prxmatch('/[[:cntrl:]]/',value)>0 or
      prxmatch('#^https?://[A-Za-z0-9][A-Za-z0-9.-]*(:[0-9]{1,5})?(/[A-Za-z0-9._~%+/-]*)?$#i',trim(value))=0);
    if not endpoint_invalid then do;
      endpoint_authority=scan(value,2,'/');
      endpoint_host=scan(endpoint_authority,1,':');
      if substr(endpoint_host,lengthn(endpoint_host),1)='.' then
        endpoint_host=substr(endpoint_host,1,lengthn(endpoint_host)-1);
      if missing(endpoint_host) or lengthn(endpoint_host)>253 or
         prxmatch('/(^|\.)-|-(\.|$)|\.\./',trim(endpoint_host))>0 then endpoint_invalid=1;
      do endpoint_index=1 to countw(endpoint_host,'.','m');
        endpoint_label=scan(endpoint_host,endpoint_index,'.','m');
        if missing(endpoint_label) or lengthn(endpoint_label)>63 then endpoint_invalid=1;
      end;
      if prxmatch('/^[0-9.]+$/',trim(endpoint_host))>0 then do;
        if countw(endpoint_host,'.','m') ne 4 then endpoint_invalid=1;
        do endpoint_index=1 to countw(endpoint_host,'.','m');
          endpoint_label=scan(endpoint_host,endpoint_index,'.','m');
          if lengthn(endpoint_label)>3 or input(endpoint_label,?? best32.)>255 then endpoint_invalid=1;
        end;
      end;
      if index(endpoint_authority,':')>0 then do;
        endpoint_port_text=scan(endpoint_authority,2,':');
        endpoint_port=input(endpoint_port_text,?? best32.);
        if missing(endpoint_port) or endpoint_port<1 or endpoint_port>65535 then endpoint_invalid=1;
      end;
      endpoint_percent_check=prxchange('s/%[0-9A-Fa-f]{2}//',-1,trim(value));
      if index(endpoint_percent_check,'%')>0 then endpoint_invalid=1;
    end;
    if endpoint_invalid then do;
      value=''; projection_status='omitted_unsupported_hpmc_url'; partial=1;
    end;
    endpoint_authority=''; endpoint_host=''; endpoint_label='';
    endpoint_port_text=''; endpoint_percent_check='';
    return;

  check_budget:
    if _error_ then do;
      call symputx('_s94m_data_error',1,'L');
      partial=1;
      /* Preserve the error without dumping the private DATA-step buffers. */
      _error_=0;
    end;
    if datetime()-started>=max_seconds and not timed_out then do;
      timed_out=1;
      partial=1;
      stop_requested=1;
      phase='limit';
      probe_name='elapsed_seconds';
      return_code=datetime()-started;
      status='truncated_time_budget';
      detail='Time budget reached between API calls. The existing SAS connection controls any in-flight timeout.';
      link status_row;
    end;
    return;

  enumeration_status:
    select (return_code);
      when (-1) status='connection_error';
      when (-3) status='no_visible_match_or_source_missing';
      when (-4) status='index_out_of_range_or_no_association';
      when (0) status='zero_count_returned';
      otherwise status='unexpected_api_return';
    end;
    if missing(detail) then
      detail='Negative return codes are preserved. Absence of a visible result does not prove absence from the deployment.';
    return;

  attribute_row:
    timestamp=put(datetime(),e8601dt26.6);
    source='METADATA_GETATTR; selected attributes only';
    if query_type='Property' and attribute='DefaultValue' and normalized_property in ('command','cmdline') then
      source='METADATA_GETATTR; launch-script projection only; command arguments omitted';
    if query_type='Property' and attribute='DefaultValue' and normalized_property='vaahpmcurl' then
      source='METADATA_GETATTR; reviewed HPMC URL default only; owner and effective state not established';
    attributes+1;
    select (attribute_rc);
      when (0) do;
        if not missing(projection_status) then status=projection_status;
        else link safe_value;
      end;
      when (-1) do;
        value='';
        status='connection_error';
      end;
      when (-2) do;
        value='';
        status='attribute_not_found';
      end;
      when (-3) do;
        value='';
        status='object_not_found';
        partial=1;
      end;
      otherwise do;
        value='';
        status='unexpected_api_return';
        partial=1;
      end;
    end;
    file s94matt encoding='utf-8' dsd dlm=',' lrecl=32767;
    put timestamp host source query_type uri attribute value attribute_rc status;
    return;

  safe_value:
    status='ok';
    if missing(value) then status='empty';
    else if prxmatch(sensitive,value)>0 then do;
      value='';
      status='omitted_sensitive_pattern';
    end;
    else if lengthn(value)>=vlength(value) then do;
      value='';
      status='omitted_possible_truncation';
      partial=1;
    end;
    return;

  context_row:
    link safe_value;
    file s94mctx encoding='utf-8' dsd dlm=',' lrecl=32767;
    put timestamp host source context_key value status;
    return;

  status_row:
    timestamp=put(datetime(),e8601dt26.6);
    file s94msts encoding='utf-8' dsd dlm=',' lrecl=32767;
    put timestamp host phase query_type uri probe_name return_code status detail;
    return;
  run;
  %let _s94m_step_rc=&syserr;

  /* If SAS reports a DATA-step error, do not imply successful enumeration. */
  data _null_;
    length timestamp $32 host $256 phase $32 query_type $40 uri $256
           probe_name $64 status $64 detail $512;
    timestamp=put(datetime(),e8601dt26.6);
    host=symget('SYSHOSTNAME');
    if missing(host) then host=sysget('COMPUTERNAME');
    if missing(host) then host=sysget('HOSTNAME');
    phase='sas_execution';
    probe_name='metadata_data_step';
    return_code=input(symget('_s94m_step_rc'),best32.);
    if input(symget('_s94m_data_error'),best32.) then return_code=max(8,return_code);
    if return_code=0 then status='data_step_ok_review_query_status';
    else if return_code<=4 then status='data_step_warning_review_log';
    else status='data_step_error_review_log';
    detail='SAS step status does not override connection guards, query failures, missing attributes or collection limits.';
    file s94msts mod encoding='utf-8' dsd dlm=',' lrecl=32767;
    put timestamp host phase query_type uri probe_name return_code status detail;
  run;
  data _null_;
    array refs[5] $8 _temporary_
      ('s94mctx' 's94mobj' 's94matt' 's94masn' 's94msts');
    do i=1 to dim(refs);
      rc=filename(refs[i]);
    end;
  run;
  %put NOTE: SAS94 metadata evidence directory: %superq(_s94m_dir);
  %put NOTE: Review metadata-status.csv. This is bounded visible metadata, not a full or effective-security export.;

%s94m_finish:
  options &_s94m_saved;
%mend sas94_collect_metadata;

%sas94_collect_metadata;
