import React from 'react';
import RunBuilder from './RunBuilder';
import RunSummary from './RunSummary';
import Configuration from './Configuration';
import MapReview from './MapReview';
import {DiagnosticList} from './Feedback';
import {reviewBlocks,uploadConfirmed} from './readiness';
import {friendly} from './workflow';
export default function Planner(props) {
    const {workspace,draft,edit,mode,setMode,save,notify,load,step,setStep,selected,setSelected,onImport,loadCompetition,validation,action,busy,run,stale,status,dirty,operations,results,routeVisible,onFocusFailure}=props;
    const objects=[...(workspace.map?.buoys||[]),...(workspace.map?.obstacles||[])];
    const approved=routeVisible&&!!workspace.approval&&!dirty&&!workspace.run_consumed;
    const mission=workspace.approval?.envelope.mission.mission_id||(workspace.execution?.generation_identity===draft.generation_identity?workspace.execution?.mission_id:null);
    const uploaded=approved&&uploadConfirmed(status,mission,operations,results);
    const pending=operations.map(id=>results[id]).filter(r=>r&&r.mission_id===mission&&['pending','running'].includes(r.state)).at(-1);
    const report=workspace.map?.track_report;
    const oldest=report?.tracks.reduce((a,b)=>a.last_observed_at<b.last_observed_at?a:b);
    const issues=[...new Set(report?.diagnostics.filter(d=>d.status==='ambiguous'||d.status==='rejected').map(d=>d.reason)||[])];
    const fit=workspace.map?.distance_fit;
    const blocks=reviewBlocks({draft,routeVisible,dirty,validation,approved,uploaded,stale,status,busy,pending,mission,offlineSurvey:!!report});
    const manual=false,competition=true;
    return <>
      <fieldset className={"step-content"+(step===3?" build-step":step===2?" configuration-step":step===1?" map-step":"")} disabled={busy}>
      {report&&<div className="callout warning">
        <strong>{report.synthetic?'Synthetic':'Unqualified'} drone survey · offline planning only</strong>
        <p>Oldest observation · {oldest.id} · {oldest.last_observed_at} · {oldest.age_s.toFixed(2)} s old at report time</p>
        <p>{report.tracks.filter(t=>t.estimate_status==='stale'||t.association_status!=='confirmed').length} stale or unresolved tracks. {issues.join(' · ')}</p>
        {fit&&<p>Distance fit · {fit.specification.source} · {fit.applied?'available for review':'raw retained'} {fit.conflicts.join(' · ')}</p>}
      </div>}
      {step===1&&<>
        {props.surveyPanel}
        {!workspace.map?<div className="map-entry-header"><span className="eyebrow">MAP PREPARATION</span><h2>Import your observations</h2><p>Load a survey, then check its objects before finding the course.</p><div className="button-row"><button onClick={loadCompetition}>Load full competition map</button><label className="button quiet">Import JSON / CSV<input aria-label="Import object map" type="file" accept=".json,.csv" onChange={onImport} hidden/></label></div></div>:<>
          <div className="map-entry-header compact-map-source"><strong>{objects.length} objects · {workspace.map.name||'Imported survey'}</strong><details><summary>Change map / source details</summary><div className="button-row"><button onClick={loadCompetition}>Load full competition map</button><label className="button quiet">Import JSON / CSV<input aria-label="Import object map" type="file" accept=".json,.csv" onChange={onImport} hidden/></label></div><p className="hint">Survey captured: {workspace.map.survey_time_source==='source'?(workspace.map.captured_at||'unknown'):'unknown / unverified'}. Imported: {workspace.map.imported_at||'unknown'}. {workspace.map.schema_version===3?'GPS map · unverified':'Simulator map'}.</p></details></div>
          {report&&<details><summary>Drone report evidence</summary>
            <p>Survey {report.survey_id} · revision {report.revision} · {report.source_mode}. Last observation {workspace.map.captured_at}.</p>
            <ul>{report.tracks.map(track=><li key={track.id}>{track.id} · {track.class_id} · {track.association_status} / {track.estimate_status} · observed {track.last_observed_at} · age {track.age_s.toFixed(2)} s at report · unvalidated 95% ellipse {track.uncertainty.ellipse_en.semi_major_m.toFixed(2)} × {track.uncertainty.ellipse_en.semi_minor_m.toFixed(2)} m (semi-axes)</li>)}</ul>
          </details>}
          {fit&&<details><summary>Raw and adjusted survey positions</summary>
            <p>East, north in metres. Select a map to replace the current track positions. Labels stay unchanged.</p>
            {['raw','adjusted'].map(key=><button key={key} disabled={key==='adjusted'&&!fit.applied} onClick={()=>{
              const buoys=workspace.map.buoys.map(b=>{
                const point=fit.points.find(p=>p.id===b.id)?.[key+'_wgs84'];
                return point?{...b,centre:{latitude:point.latitude_deg,longitude:point.longitude_deg}}:b;
              });
              run(async()=>{await save({...workspace,map:{...workspace.map,buoys}},true);setSelected("");});
            }}>Use {key} positions</button>)}
            <ul>{fit.points.map(p=><li key={p.id}>{p.id} · {p.raw_enu_m.slice(0,2).map(v=>v.toFixed(3)).join(', ')} → {p.adjusted_enu_m.slice(0,2).map(v=>v.toFixed(3)).join(', ')}</li>)}</ul>
          </details>}
          <MapReview {...props}/>
        </>}
      </>}
      {step===2&&<Configuration {...props}/>}
      {step===3&&<RunBuilder {...props} selectedCard={props.selectedCard} onSelect={props.onTaskSelected}/>}
      {step===4&&<>
        <h2>{draft.planning_mode==='return'?'Review return to starting area':'Review & execute'}</h2>
        <p>Planning never moves the boat. Validate, Approve, Upload/readback and Start are separate actions.</p>
        {draft.planning_mode==='return'&&<p className="callout">Return target: {draft.return_target.latitude.toFixed(7)}, {draft.return_target.longitude.toFixed(7)} · 1 m stopping area. Select Loiter for armed replacement upload, or disarm outside Auto. Finish at ≤0.20 m/s for 5 seconds, then Loiter.</p>}
        {draft.planning_mode==='run'&&<RunSummary draft={draft} mission={mission} status={status}/>}
        <div className="route-summary"><strong>{draft.waypoints.length} {draft.waypoints.length===1?'waypoint':'waypoints'}{draft.partial_attempt?' · Partial attempt':''}</strong><span title={draft.attempt?.captured_at}>{draft.attempt?.captured_at?`Start captured ${new Date(draft.attempt.captured_at).toLocaleTimeString()} · ${draft.attempt.start_source==='live'?'Live boat':'Manual start'}`:''}</span><span>{draft.speed_m_s} m/s · {draft.clearance_m} m required buffer</span><span>{dirty?'Edited draft · needs validation':approved?'Approved route':validation?.valid?'Validation passed':'Draft · needs validation'}</span></div>
        {!draft.waypoints.length&&<p className="callout">Use Edit on map to add waypoints, or generate a task route in Task setup.</p>}
        <button onClick={()=>{setStep(3);setMode('inspect');}}>Edit run cards</button>
        {draft.planning_notice&&<p className="callout warning">{draft.planning_notice}</p>}<DiagnosticList errors={validation?.errors||[]} onFocus={onFocusFailure}/>
        {(validation?.tower_shortfalls?.length>0||validation?.preferred_shortfalls?.length>0)&&<details className="preference-notes"><summary>Preferred clearance · {(validation?.tower_shortfalls?.length||0)+(validation?.preferred_shortfalls?.length||0)} notes</summary><p className="hint">Soft preferences may yield. These notes do not block approval when all mandatory checks pass.</p>{validation?.tower_shortfalls?.map(s=><p className="callout warning" key={`${s.leg}-${s.object_id}`}>Leg {s.leg+1}: {friendly(s.object_id)} · {s.clearance_m.toFixed(2)} m from the object point, inside its {s.preferred_m} m soft zone. Hard exclusion remains satisfied.</p>)}{validation?.preferred_shortfalls?.map(s=><p className="callout warning" key={s.leg}>Section {s.leg+1}: {s.clearance_m.toFixed(2)} m achieved clearance, below preferred.</p>)}</details>}
        <div className="review-actions"><div><button className="primary" disabled={!!blocks.validate} aria-describedby="validate-reason" onClick={()=>action('validate')}>1. Validate route</button>{blocks.validate&&<p className="action-reason" id="validate-reason">{blocks.validate}</p>}</div><div><button disabled={!!blocks.approve} aria-describedby="approve-reason" onClick={()=>action('approve')}>{approved?'2. Approved ✓':'2. Approve route'}</button>{blocks.approve&&<p className="action-reason" id="approve-reason">{blocks.approve}</p>}</div></div>
        <div className="vehicle-card"><div><strong>{stale?'Boat offline':'Boat connected'}</strong><span>{stale?'You can still plan and save. Connect the boat to upload.':status?.detail}</span></div><div className="review-actions"><div><button disabled={!!blocks.upload} aria-describedby="upload-reason" onClick={()=>action('upload')}>3. Upload to boat</button>{blocks.upload&&<p className="action-reason" id="upload-reason">{blocks.upload}</p>}</div><div><button className="start-button" disabled={!!blocks.start} aria-describedby="start-reason" onClick={()=>action('start')}>{manual?'4. Go':'4. Start mission'}</button>{blocks.start&&<p className="action-reason" id="start-reason">{blocks.start}</p>}</div></div></div>
        <details id="command-results"><summary>Command results</summary>{operations.slice(-8).reverse().map(id=><p className="operation" key={id}>{friendly(results[id]?.command||'Request')} · {results[id]?.state||'Waiting'} · {results[id]?.detail||id}</p>)}</details>
      </>}
      </fieldset>
    </>;
}

export function WorkflowNav({step,setStep,setMode,busy,workspace,routeVisible}) {
    return <nav className="workflow-nav" aria-label="Planning views">{[[1,'Map','Review the course'],[2,'Configure','Shared distances & limits'],[3,'Build run','Tasks & assignments'],[4,'Review & execute','Route & boat commands']].map(([n,label,description])=><button key={n} aria-current={step===n?'page':undefined} disabled={busy||(!workspace.map&&n!==1)||(n===4&&!routeVisible)} onClick={()=>{setStep(n);setMode('inspect');}}><b>{String(n).padStart(2,'0')}</b><span><strong>{label}</strong><small>{description}</small></span></button>)}</nav>;
}
