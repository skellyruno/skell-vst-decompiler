// Reconcile historical reports by SHA-256, not vendor code or execution.
import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
export function buildLedger(data, manifest) {
    const check=(condition,why)=>{if(!condition)throw new Error(why)};
    const validHash=s=>typeof s==="string"&&/^[a-f0-9]{64}$/.test(s);
    const count=(v,tag)=>{check(Number.isSafeInteger(v)&&v>=0,"invalid count: "+tag);return v};
    const rows=data.census.census.rows;
    check(rows.length===44,"unexpected corpus size");
    const byHash=new Map(),byName=new Map(),issues=[],outside=[];
    for(const r of rows){
        check(validHash(r.sha256),"missing corpus SHA-256");
        check(!byHash.has(r.sha256)&&!byName.has(r.name),"duplicate corpus identity");
        const t={name:r.name,binary_sha256:r.sha256,identity_scope:"historical module fingerprint",unwind_records:count(r.records,"unwind"),evidence:{},control_map_verified:false,host_behavior_verified:false};
        byHash.set(r.sha256,t);byName.set(r.name,t);
    }
    const seen=new Set();
    function attach(source,r,h,name,metrics) {
        check(validHash(h),"invalid evidence digest: "+source);
        const t=byHash.get(h);
        if(!t){
            if(byName.has(name))issues.push({source,name,reason:"name matches but fingerprint differs",observed_sha256:h});
            else outside.push({source,name,sha256:h});
            return;
        }
        const key=source+"|"+h;check(!seen.has(key),"duplicate evidence row: "+key);seen.add(key);
        // Hash is authoritative. Report name may be an alias, not a second target.
        t.evidence[source]={reported_name:name,...metrics};
    }
    for(const r of data.dep.rows)attach("dependency",r,r.sha256,r.name,{scopes:count(r.scopes,"dependency scopes"),ordinary_imports:count(r.ordinary,"imports"),local_entry:count(r.local_entry,"local entries"),import_boundary:count(r.import_boundary,"import boundaries")});
    for(const r of data.census.control_flow.rows)attach("control_flow",r,r.sha256,r.name,{scopes:count(r.scopes,"flow scopes"),indirect_sites:count(r.indirect_sites,"indirect"),decoder_disagreements:count(r.gnu_side_decoder_disagreements,"decoder disagreements")});
    for(const r of data.dispatch.replay.rows)attach("decoder_replay",r,r.sha256,r.name,{scopes:count(r.scopes,"replay scopes"),remaining_disagreements:count(r.remaining,"remaining disagreements"),memory_dynamic:count(r.memory_dynamic,"dynamic memory"),register_dynamic:count(r.register_dynamic,"dynamic register")});
    for(const r of data.dispatch.vmr.rows)attach("wrapper",r,r.sha256,r.name,{candidate_wrappers:count(r.wrappers.length,"wrapper count"),load_candidates:count(r.load_candidates,"load candidates")});
    for(const r of data.anchor.modules)attach("arithmetic_survey",r,r.sha256,r.name,{sampled_extents:count(r.sampled_extents,"sampled"),remaining_high_arithmetic:count(r.remaining_high_arithmetic,"unclassified arithmetic")});
    for(const [name,r] of Object.entries(data.state.modules))attach("state_checkpoints",r,r.binary_sha256,name,{scopes:count(r.scopes.length,"state scopes"),verified_sites:r.scopes.reduce((s,x)=>s+count(x.verified_sites.length,"verified sites"),0),unverified_sites:r.scopes.reduce((s,x)=>s+count(x.unverified_sites.length,"unverified sites"),0)});
    for(const r of data.nav.sources)attach("parameter_navigation",r,r.binary_sha256,r.source,{references:count(r.reference_count,"references"),reader_candidates:count(r.reader_candidates,"reader candidates"),uncovered_sites:count(r.uncovered_sites,"uncovered")});
    const moduleRows=[...byHash.values()].sort((a,b)=>a.name.localeCompare(b.name,"en"));
    const manifestNames=new Set(manifest.engine_names);
    check(manifestNames.size===manifest.engine_names.length,"duplicate manifest names");
    const vmrNames=moduleRows.filter(r=>r.name.endsWith(".epl")).map(r=>r.name);
    const missingFromManifest=vmrNames.filter(x=>!manifestNames.has(x));
    const unmatchedManifest=[...manifestNames].filter(x=>!vmrNames.includes(x));
    for(const t of moduleRows){
        const e=t.evidence;
        const mapping=e.parameter_navigation;
        t.next_gate=!e.dependency?.scopes?"processor identity and public host control inventory":(!e.decoder_replay?.scopes&&!e.state_checkpoints?.scopes&&!e.arithmetic_survey?.sampled_extents?"independent public control sweep; distinguish wrapper from active processor":(mapping?.reader_candidates?"verify public control readback and active response":"qualified public parameter captures and held-out response"));
        t.manifest_name_listed=manifestNames.has(t.name);
        if(t.name==="Trackspacer25.vst3"){t.recreation_excluded=true;t.next_gate="read-only evidence only; no recreation";}
    }
    const evo=data.evo,flang=data.flangus.binary;
    check(validHash(evo.binary_sha256)&&validHash(flang.sha256),"invalid legacy fingerprint");
    const legacy=[
        {name:"Auto-Tune Evo",binary_sha256:evo.binary_sha256,identity_scope:"legacy x86 metadata, not active engine proof",control_map_verified:false,host_behavior_verified:false,next_gate:"legitimate compatible 32-bit host; public control inventory"},
        {name:"Fruity Flangus",binary_sha256:flang.sha256,identity_scope:"historical x64 legacy format factory metadata",control_map_verified:false,host_behavior_verified:false,next_gate:"authorized native host observations and public control inventory"},
        {name:"IR1",binary_sha256:null,container_sha256:"a3fb233756abe58c87dbf5ee13ee44dba83322dba767e85161659b310fde28d8",identity_scope:"WaveShell container only; IR1 processor fingerprint absent",control_map_verified:false,host_behavior_verified:false,next_gate:"identify licensed IR1 processor through supported host"}
    ];
    check(new Set([...moduleRows.map(t=>t.binary_sha256),evo.binary_sha256,flang.sha256]).size===46,"duplicate legacy identity");
    const hist=data.transfer.totals;
    const stats={
        planning_targets:moduleRows.length+legacy.length,core_modules:moduleRows.length,
        dependency_reports:moduleRows.filter(t=>t.evidence.dependency).length,
        nonempty_dependency_scopes:moduleRows.filter(t=>t.evidence.dependency?.scopes>0).length,
        nonempty_flow_scopes:moduleRows.filter(t=>t.evidence.control_flow?.scopes>0).length,
        nonempty_decoder_replay_scopes:moduleRows.filter(t=>t.evidence.decoder_replay?.scopes>0).length,
        wrapper_candidates:moduleRows.filter(t=>t.evidence.wrapper).length,
        arithmetic_survey_modules:moduleRows.filter(t=>t.evidence.arithmetic_survey).length,
        state_checkpoint_modules:moduleRows.filter(t=>t.evidence.state_checkpoints).length,
        parameter_navigation_modules:moduleRows.filter(t=>t.evidence.parameter_navigation).length,
        named_reader_candidates:moduleRows.filter(t=>t.evidence.parameter_navigation?.reader_candidates>0).length,
        completed_control_maps:0,completed_host_behavior:0,identity_conflicts:issues.length,noncorpus_rows:outside.length,
        unresolved_transfer_historical:count(hist.remaining_unresolved,"unresolved"),
        historical_boundary_conflicts:count(hist.new_total_boundary_conflicts,"boundary"),
        historical_guarded_candidates:count(hist.new_guarded_paths,"guards")
    };
    return {schema:1,scope:"Historical exact-fingerprint evidence reconciliation, not new binary disassembly or runtime identification",stats,modules:moduleRows,other_targets:legacy,issues,outside_corpus:outside,manifest_audit:{...manifest,matched_module_names:vmrNames.length-missingFromManifest.length,missing_from_manifest:missingFromManifest,unmatched_manifest_names:unmatchedManifest},notes:["Transfer-triage totals are historical aggregate only: per-module rows lack fingerprints, so no name-only identity join.","Wrapper and arithmetic evidence is not active DSP identification.","No increase in earlier planning tiers; no authorized reference-host capture added.","IR1 container fingerprint comes from docs/IR_CONVOLUTION_RESEARCH_20261127.md."]};
}
export function regression(build,data,manifest){
    const ok=(c,label)=>{if(!c)throw new Error("test: "+label)};
    const clone=o=>JSON.parse(JSON.stringify(o));
    const result=build(data,manifest);
    ok(result.stats.planning_targets===47,"47 targets");
    ok(result.stats.core_modules===44&&result.stats.dependency_reports===44,"44 fingerprints");
    ok(result.manifest_audit.matched_module_names===31&&result.manifest_audit.unmatched_manifest_names.length===0,"manifest names");
    ok(result.stats.completed_control_maps===0&&result.stats.completed_host_behavior===0,"no promotion");
    ok(result.modules.find(t=>t.name==="A1TriggerGate-x64.vst3").evidence.parameter_navigation.reported_name==="A1TriggerGate-x64(1).vst3","hash alias");
    ok(result.other_targets.find(t=>t.name==="IR1").binary_sha256===null,"container is not processor");
    ok(result.outside_corpus.some(t=>t.name==="Skelly Master.vst3"),"owned plugin separate");
    let d=clone(data);d.dep.rows[0].sha256="f".repeat(64);let a=build(d,manifest);ok(a.stats.identity_conflicts===1&&a.stats.dependency_reports===43,"mismatched hash quarantined");
    d=clone(data);d.dep.rows.push(d.dep.rows[0]);let threw=false;try{build(d,manifest)}catch(e){threw=true}ok(threw,"duplicate source rejected");
    d=clone(data);d.census.census.rows[1].sha256=d.census.census.rows[0].sha256;threw=false;try{build(d,manifest)}catch(e){threw=true}ok(threw,"duplicate identity rejected");
    d=clone(data);d.dep.rows[0].scopes=-1;threw=false;try{build(d,manifest)}catch(e){threw=true}ok(threw,"invalid counter rejected");
    d=clone(data);d.nav.sources[0].binary_sha256="x";threw=false;try{build(d,manifest)}catch(e){threw=true}ok(threw,"bad hash rejected");
    return 12;
}
const paths={
  "census": "reports/native_scoped/corpus_unwind_state_provenance_2026_11_26.json",
  "dep": "reports/native_scoped/dependency_boundary_audit_2026_11_26.json",
  "dispatch": "reports/native_scoped/dispatch_wrapper_leaf_2026_11_26.json",
  "anchor": "reports/native_scoped/anchor_survey_2026_11_26.json",
  "state": "reports/native_scoped/processor_state_trace_2026_11_26.json",
  "nav": "reports/native_scoped/parameter_navigation_summary.json",
  "evo": "reports/evo_legacy_metadata_2026-11-24.json",
  "flangus": "reports/flangus_intake_2026-11-24.json",
  "transfer": "reports/native_scoped/transfer_triage_2026_11_26.json"
};
const manifest={
  "manifest_sha256": "57daa87973f349635e10dd4ed13b7ab76ba7355b790876f3aba0a5ad522a4ce9",
  "archive_sha256_declared": "353f23373ac05d7b2121c313073f08c708e879d839115d4ce5d30657732f481e",
  "declared_bytes": 795482157,
  "part_size_sum": 795482157,
  "parts": 4,
  "engine_names": [
    "AirEQAir.epl",
    "AirEQEarth.epl",
    "Blackbird Studio.epl",
    "Classic Instruments.epl",
    "CS-EQ.epl",
    "CS-Lift.epl",
    "Custom Opto.epl",
    "FG-116 Modern.epl",
    "FG-116 Vintage.epl",
    "FG-116.epl",
    "FG-2A.epl",
    "FG-401.epl",
    "FG-73.epl",
    "FG-76.epl",
    "FG-A.epl",
    "FG-Bomber.epl",
    "FG-N.epl",
    "FG-S.epl",
    "FG-Stress.epl",
    "Gate Classic.epl",
    "Gate Drums.epl",
    "Hollywood.epl",
    "London.epl",
    "New York.epl",
    "Revival.epl",
    "The Monster.epl",
    "Trimmer.epl",
    "U73b.epl",
    "VCC Channel.epl",
    "VCC MixBuss.epl",
    "VMC Classic Tubes.epl"
  ],
  "note": "Recovered Drive manifest only. Part bytes not downloaded, archive and individual engine SHA-256 not reverified."
};
if(process.argv[1] && resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const data=Object.fromEntries(Object.entries(paths).map(([k,p])=>[k,JSON.parse(readFileSync(p,'utf8'))]));
 const result=buildLedger(data,manifest);const tests=regression(buildLedger,data,manifest);
 console.log(JSON.stringify({tests,...result.stats}));
 if(process.argv[2])writeFileSync(process.argv[2],JSON.stringify(result,null,2)+'\n',{flag:'wx'});
}
