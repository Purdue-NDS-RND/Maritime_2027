import React, {useEffect, useState} from 'react';
import {api} from './api';
import {gps} from './buffers';

export function ellipsePoints(o) {
    const a=o.angle_ccw_from_east_rad, ref={latitude:o.latitude_deg,longitude:o.longitude_deg};
    return Array.from({length:48},(_,i)=>{
        const x=o.semi_major_m*Math.cos(i*Math.PI/24), y=o.semi_minor_m*Math.sin(i*Math.PI/24);
        return gps([x*Math.cos(a)-y*Math.sin(a),x*Math.sin(a)+y*Math.cos(a)],ref);
    });
}

export default function DroneSurvey({mapRef,leaflet:L,onReview,hasMap}) {
    const [data,setData]=useState(null), [error,setError]=useState(''), [pending,setPending]=useState(false);
    const [survey,setSurvey]=useState(''), [profile,setProfile]=useState('competition');
    const [visible,setVisible]=useState(false), [retry,setRetry]=useState(null);
    useEffect(()=>{
        let active=true,timer;
        async function poll(){
            let delay=1000;
            try {
                const view=await api('drone/status');
                if(active)setData(view);
                if(!view.enabled)delay=15000;
            } catch {
                if(active)setData(old=>old&&{...old,connected:false,live:{},error:'GCS link unavailable'});
            }
            if(active)timer=setTimeout(poll,delay);
        }
        poll();
        return ()=>{active=false;clearTimeout(timer);};
    },[]);
    const s=data?.status, objects=data?.live?.['drone/survey/objects'];
    const position=data?.live?.['drone/position'], image=data?.live?.['drone/camera/preview'];
    const active=s?.phase==='collecting';
    useEffect(()=>{
        const map=mapRef?.current;
        if(!map||!visible||!active)return;
        const layer=L.layerGroup().addTo(map);
        for(const o of objects?.objects||[]){
            const color=objects.stale||o.estimate_status==='stale'?'#9ca3af':o.association_status==='confirmed'?'#22d3ee':'#fbbf24';
            L.polygon(ellipsePoints(o),{color,weight:1,interactive:false}).addTo(layer);
            const label=document.createElement('span');
            label.textContent=o.id+' · '+o.class_id+' · '+o.association_status+' · '+o.estimate_status+' · '+o.last_observed_at;
            L.circleMarker([o.latitude_deg,o.longitude_deg],{color,radius:5,fillOpacity:.65})
                .bindTooltip(label).addTo(layer);
        }
        const p=position?.payload;
        if(p&&!position.stale&&Number.isFinite(p.latitude_deg)&&Number.isFinite(p.longitude_deg)){
            L.circleMarker([p.latitude_deg,p.longitude_deg],{color:'#a78bfa',radius:8}).bindTooltip('Drone').addTo(layer);
        }
        return ()=>layer.remove();
    },[objects,position,active,visible,L,mapRef]);
    if(!data?.enabled)return null;

    async function perform(fn){
        setPending(true);setError('');
        try{await fn();}
        catch(err){setError(err.message);}
        finally{setPending(false);}
    }
    async function command(action,previous){
        await perform(async()=>{
            const start=action==='start';
            const body=previous||{
                action, request_id:crypto.randomUUID(),
                run_id:start?(await api('drone/runs','POST',{})).run_id:s.run_id,
                survey_id:start?survey:s.survey_id,
                ...(action==='finish'?{expected_revision:s.revision}:{}),
                ...(['start','configure'].includes(action)?{profile}:{})
            };
            setRetry(body);
            await api('drone/commands','POST',body);
            setRetry(null);
            if(start){setVisible(true);setSurvey('');}
            if(!start&&action!=='configure')setVisible(false);
        });
    }
    const heartbeat=data.live['drone/heartbeat'];
    const progress=data.live['drone/survey/progress']?.payload;
    const alert=data.live['drone/alerts'];
    const extra=['drone/status','drone/perception/diagnostics','boat/heartbeat','boat/diagnostics']
        .map(key=>[key,data.live[key]]).filter(([,sample])=>!!sample);
    return <details className="drone-survey">
      <summary>Drone survey · {data.connected?s.phase:'offline'} · {data.reports.length} saved</summary>
      <p>Survey controls affect recording only. Flight controls are separate.</p>
      {s&&<p>{s.survey_id||'Idle'} · {s.profile} · revision {s.revision} · {s.bag_running?'Recording sensors':'Sensor bag off'} · {(s.free_bytes/1e9).toFixed(1)} GB free</p>}
      <p>ROS {heartbeat&&!heartbeat.stale?'connected':'waiting'} · {s?.dropped||0} dropped · {Math.round((heartbeat?.payload?.ros_payload_bps||0)/1000)} kbps</p>
      {alert&&!alert.stale&&<p role="alert">{JSON.stringify(alert.payload)}</p>}
      {!!extra.length&&<details><summary>Device telemetry</summary>
        {extra.map(([key,sample])=><div key={key}><strong>{key} · {sample.stale?'Stale':'Received'}</strong>
          <p>{JSON.stringify(sample.payload)}</p></div>)}
      </details>}
      {active&&progress?.coverage&&<p>Coverage · {JSON.stringify(progress.coverage)}</p>}
      {active&&s?.revision>0&&(progress?.input_age_s==null||progress.input_age_s>4)&&<p role="alert">Waiting for fresh perception data</p>}
      {(error||data.error||s?.fault)&&<p role="alert">{error||data.error||s.fault}</p>}
      <fieldset disabled={pending||!data.connected}>
        {!active&&<label>Survey ID<input value={survey} placeholder="Match the perception survey ID" maxLength={96} onChange={e=>setSurvey(e.target.value)}/></label>}
        <label>Transmission<select value={profile} onChange={e=>setProfile(e.target.value)}>
          <option value="competition">Competition</option><option value="debug">Debug</option>
        </select></label>
        <div className="button-row">
          {active?<><button onClick={()=>command('configure')}>Apply profile</button>
            <button disabled={!s.revision} onClick={()=>command('finish')}>Finish survey</button>
            <button className="quiet" onClick={()=>window.confirm('Cancel collection without a final report?')&&command('cancel')}>Cancel survey</button></>:
            <button disabled={!/^[a-zA-Z0-9][a-zA-Z0-9_.-]*$/.test(survey)} onClick={()=>command('start')}>Start collection</button>}
          <button className="quiet" onClick={()=>perform(async()=>{
              const results=await api('drone/sync','POST',{});
              const failed=results.find(i=>i.error);if(failed)throw new Error(failed.error);
          })}>Sync reports</button>
          {retry&&<button onClick={()=>command(retry.action,retry)}>Retry {retry.action}</button>}
        </div>
      </fieldset>
      {active&&<>
        <label><input type="checkbox" checked={visible} onChange={e=>setVisible(e.target.checked)}/> Show preview layer</label>
        {objects&&<><p>{objects.synthetic?'Synthetic':'Unverified'} · {objects.objects.length} tracks · {objects.stale?'Link stale':objects.state_at}</p>
          <button className="quiet" disabled={!objects.objects.length} onClick={()=>{
            setVisible(true);mapRef.current.fitBounds(objects.objects.map(o=>[o.latitude_deg,o.longitude_deg]),{padding:[40,40],maxZoom:22});
          }}>Fit survey preview</button></>}
        {image?.payload?.jpeg&&<img width="100%" alt="Debug camera preview" src={'data:image/jpeg;base64,'+image.payload.jpeg}/>}
      </>}
      {data.reports.map(item=><div key={item.transfer_id} className="survey-receipt">
        <span>{item.synthetic?'Synthetic':'Unverified'} · {item.survey_id} · r{item.revision}<br/>{item.finished_at} · {item.ack_at?'Acknowledged':'Saved locally'}</span>
        <button disabled={pending} onClick={()=>{
          if(!hasMap||window.confirm('Replace the current course with this report for review? Saved reports stay in the inbox.')){
              setVisible(false);onReview(item.transfer_id);
          }
        }}>Open for review</button>
      </div>)}
    </details>;
}
