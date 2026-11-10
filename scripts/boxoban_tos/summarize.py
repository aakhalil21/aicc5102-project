"""Compact saved-only Boxoban tables and group figures."""
from __future__ import annotations

from collections import Counter
import csv
import json
from pathlib import Path
from statistics import mean,median,stdev

from .generation import OUT,SEEDS,read
from .data import SELECTION
from .evaluate import ORDER,RUNS,prior_records

GROUPS=("unfiltered","medium","hard")
STATUS_COLUMNS=("VALID_SOLUTION","INVALID_SOLUTION","SEARCH_EXHAUSTED","TIME_LIMIT","STATE_LIMIT","MEMORY_LIMIT","COMPONENT_ERROR")
RESOURCE={"TIME_LIMIT","STATE_LIMIT","MEMORY_LIMIT"}


def write_csv(path,rows):
    if not rows:return
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def summarize():
    selected=read(SELECTION)["evaluation"]
    expected={g:[x["id"] for x in selected if x["group"]==g] for g in GROUPS}
    all_records={impl:prior_records(RUNS/f"{impl}.jsonl") for impl in ORDER}
    rows=[]
    for impl in ORDER:
        records=all_records[impl]
        check_path=OUT/impl/"component_checks.json" if impl!="reference" else None
        check=read(check_path) if check_path and check_path.exists() else None
        complete_generation=(impl=="reference" or
                             all((OUT/impl/f"{i:02d}_{stage}_response.json").exists()
                                 for i,stage in ((1,"successor"),(2,"goal"))))
        for group in GROUPS:
            subset=[records[i] for i in expected[group] if i in records]
            counts=Counter(x["status"] for x in subset)
            wall=[x["worker_wall_seconds"] for x in subset]
            search=[x["search_seconds"] for x in subset if "search_seconds" in x]
            completed=[x["worker_wall_seconds"] for x in subset if x["status"] not in RESOURCE]
            expanded=[x["expanded"] for x in subset if "expanded" in x]
            generated=[x["generated"] for x in subset if "generated" in x]
            discovered=[x["discovered"] for x in subset if "discovered" in x]
            peak=[x["peak_worker_rss_bytes"]/(1024**2) for x in subset]
            row={"implementation":impl,"group":group,"planned":len(expected[group]),"evaluated":len(subset),
                 "generation_status":"REFERENCE" if impl=="reference" else ("COMPLETE" if complete_generation else "GENERATION_FAILED"),
                 "source_check":"REFERENCE" if impl=="reference" else ("NOT_RUN" if check is None else ("PASS" if set(check.get("source_checks",{}))=={"successor","goal"} and all(v["source_safe"] for v in check["source_checks"].values()) else "FAILED")),
                 "semantic_check":"REFERENCE" if impl=="reference" else (check.get("semantic",{}).get("status","NOT_RUN") if check else "NOT_RUN"),
                 **{status:counts[status] for status in STATUS_COLUMNS},
                 "valid_percent_all_planned":100*counts["VALID_SOLUTION"]/len(expected[group]) if len(subset)==len(expected[group]) else None,
                 "resource_limited":sum(counts[s] for s in RESOURCE),
                 "resource_limit_percent_all_planned":100*sum(counts[s] for s in RESOURCE)/len(expected[group]) if len(subset)==len(expected[group]) else None,
                 "summed_worker_wall_seconds_including_censored":sum(wall),
                 "median_worker_wall_seconds_including_censored":median(wall) if wall else None,
                 "search_duration_records":len(search),
                 "summed_search_seconds_including_capped":sum(search),
                 "median_search_seconds_including_capped":median(search) if search else None,
                 "completion_only_wall_median_seconds":median(completed) if completed else None,
                 "expanded_records":len(expanded),"summed_expanded_where_recorded":sum(expanded),
                 "mean_expanded_where_recorded":mean(expanded) if expanded else None,
                 "generated_records":len(generated),"summed_generated_where_recorded":sum(generated),
                 "mean_generated_where_recorded":mean(generated) if generated else None,
                 "discovered_records":len(discovered),"summed_discovered_where_recorded":sum(discovered),
                 "mean_discovered_where_recorded":mean(discovered) if discovered else None,
                 "max_peak_worker_rss_mib":max(peak) if peak else None,
                 "mean_peak_worker_rss_mib":mean(peak) if peak else None}
            rows.append(row)
    write_csv(OUT/"outcomes_by_group.csv",rows)
    paired=[]
    reference=all_records["reference"]
    for seed in SEEDS:
        impl=f"seed_{seed}";generated=all_records[impl]
        for group in GROUPS:
            pairs=[(reference[i],generated[i]) for i in expected[group] if i in reference and i in generated]
            paired.append({"implementation":impl,"group":group,"planned":20,"paired_evaluated":len(pairs),
                           "both_valid":sum(a["status"]==b["status"]=="VALID_SOLUTION" for a,b in pairs),
                           "reference_only_valid":sum(a["status"]=="VALID_SOLUTION" and b["status"]!="VALID_SOLUTION" for a,b in pairs),
                           "generated_only_valid":sum(a["status"]!="VALID_SOLUTION" and b["status"]=="VALID_SOLUTION" for a,b in pairs),
                           "neither_valid":sum(a["status"]!="VALID_SOLUTION" and b["status"]!="VALID_SOLUTION" for a,b in pairs),
                           "same_status":sum(a["status"]==b["status"] for a,b in pairs)})
    write_csv(OUT/"paired_reference_generated.csv",paired)
    aggregates=[]
    for group in GROUPS:
        three=[r for r in rows if r["group"]==group and r["implementation"]!="reference" and r["evaluated"]==20]
        accuracies=[r["valid_percent_all_planned"] for r in three]
        rates=[r["resource_limit_percent_all_planned"] for r in three]
        aggregates.append({"group":group,"executable_complete_seeds":len(three),
                           "accuracy_mean_percent":mean(accuracies) if accuracies else None,
                           "accuracy_sample_sd_percent":stdev(accuracies) if len(accuracies)>1 else None,
                           "resource_rate_mean_percent":mean(rates) if rates else None,
                           "resource_rate_sample_sd_percent":stdev(rates) if len(rates)>1 else None})
    write_csv(OUT/"seed_aggregates.csv",aggregates)
    costs=[]
    for seed in SEEDS:
        base=OUT/f"seed_{seed}";responses=[];errors=[]
        for i,stage in ((1,"successor"),(2,"goal")):
            response=base/f"{i:02d}_{stage}_response.json";error=base/f"{i:02d}_{stage}_error.json"
            if response.exists():responses.append(read(response))
            if error.exists():errors.append(read(error))
        costs.append({"seed":seed,"attempts":len(responses)+len(errors),"successful_responses":len(responses),
                      "errors":len(errors),"input_tokens":sum((r.get("usage") or {}).get("prompt_tokens",0) for r in responses),
                      "output_tokens":sum((r.get("usage") or {}).get("completion_tokens",0) for r in responses),
                      "total_recorded_tokens":sum((r.get("usage") or {}).get("total_tokens",0) for r in responses),
                      "missing_usage":sum(r.get("usage") is None for r in responses)+len(errors),
                      "summed_api_request_seconds":sum(r["duration_seconds"] for r in responses+errors),
                      "returned_models":",".join(sorted({str(r.get("returned_model")) for r in responses})),
                      "system_fingerprint":";".join(sorted({str(r.get("system_fingerprint")) for r in responses}))})
    write_csv(OUT/"generation_costs.csv",costs)
    aggregate={"planned_per_implementation":60,"reference_evaluated":len(reference),
               "generated_evaluated":{str(s):len(all_records[f"seed_{s}"]) for s in SEEDS},
               "total_local_worker_wall_seconds":sum(r["worker_wall_seconds"] for records in all_records.values() for r in records.values()),
               "new_generation_attempts":sum(r["attempts"] for r in costs),
               "new_generation_total_recorded_tokens":sum(r["total_recorded_tokens"] for r in costs),
               "new_generation_api_request_seconds":sum(r["summed_api_request_seconds"] for r in costs),
               "local_search_api_calls":0}
    (OUT/"aggregate.json").write_text(json.dumps(aggregate,indent=2)+"\n",encoding="utf-8")
    figure(rows)
    print("Saved outcome, paired, aggregate and generation-cost tables",aggregate)


def figure(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.2),sharey=True)
    for k,metric in enumerate(("valid_percent_all_planned","resource_limit_percent_all_planned")):
        ax=axes[k]
        for j,impl in enumerate(ORDER):
            vals=[next(r[metric] for r in rows if r["group"]==g and r["implementation"]==impl) for g in GROUPS]
            vals=[float("nan") if v is None else v for v in vals]
            xs=[i+(j-1.5)*0.19 for i in range(3)]
            ax.bar(xs,vals,width=0.18,label=impl)
        ax.set_xticks(range(3),GROUPS)
        ax.set_ylim(0,100);ax.grid(axis="y",alpha=.2)
        ax.set_title("Validated solutions" if k==0 else "Resource-limited outcomes")
        ax.set_ylabel("Percent of 20 planned levels per group")
    handles,labels=axes[1].get_legend_handles_labels()
    fig.legend(handles,labels,loc="lower center",ncol=4,frameon=False,
               bbox_to_anchor=(.5,-.02),fontsize=9)
    fig.suptitle("Boxoban initial 60-level evaluation; limits are unresolved")
    fig.tight_layout(rect=(0,.05,1,1))
    path=OUT/"success_and_resource_by_group.png"
    fig.savefig(path,dpi=160)
    plt.close(fig)


if __name__=="__main__":summarize()
