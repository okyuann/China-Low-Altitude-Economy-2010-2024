"""Joint uncertainty, temporal permutation and threshold diagnostics."""
import itertools
import math

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from metrics import CLOSE, GROSS, REGIONS, TOL, pair_details, qualifies, write_table


DRAWS = 10000
SEED = 20261206


def monte_carlo(transforms, groups, domain_names, years, base, out):
    rng = np.random.default_rng(SEED)
    t, n, d = len(years), len(REGIONS), len(groups)
    scores = np.empty((DRAWS,t,n))
    end_below = np.zeros((n,d))
    i, k = np.triu_indices(n,1)
    mixed_count = np.zeros(len(i))
    base_mixed_count = np.zeros(len(i))
    comparable = 0
    design_rows = []
    for draw in range(DRAWS):
        norm = rng.integers(2)
        x = transforms[norm]
        chosen = [np.delete(ix, rng.integers(len(ix))) if len(ix)>1 and rng.random()<.5 else ix for ix in groups]
        w = rng.dirichlet(np.full(d,4.))
        assert abs(w.sum()-1) < TOL and w.min() > 0
        profile = np.stack([x[:,ix].mean(axis=1) for ix in chosen], axis=-1).reshape(t,n,d)
        power = rng.integers(2)
        scores[draw] = np.square(np.sqrt(profile) @ w) if power else profile @ w
        end = profile[-1]
        end_below += end < np.median(end, axis=0) - TOL
        delta = (end[i] - end[k])*w
        mixed = (delta.max(axis=1)>TOL) & (delta.min(axis=1)<-TOL)
        mixed_count += mixed
        if norm == 0 and power == 0:
            base_mixed_count += qualifies(abs(delta.sum(axis=1)), abs(delta).sum(axis=1), mixed)
            comparable += 1
        design_rows.append([draw+1, ("minmax","midrank")[norm], ("arithmetic","power_half")[power],
                            " ".join(str(j) for ix in chosen for j in ix), *w])
    write_table(pd.DataFrame(design_rows,columns=["draw","normalization","aggregation","selected_zero_based_columns",
                                                  *["weight_"+d for d in domain_names]]), out, "mc_designs")
    assert np.isfinite(scores).all() and scores.min() >= -TOL and scores.max() <= 1+TOL
    ranks = rankdata(-scores, axis=-1)
    rmin = rankdata(-scores, method="min", axis=-1)
    rmax = rankdata(-scores, method="max", axis=-1)
    top = np.clip((4.-rmin)/(1+rmax-rmin),0,1).mean(axis=0)
    np.testing.assert_allclose(top.sum(axis=1),3.)
    base_ranks = rankdata(-base,axis=-1)
    steadiness = np.mean(abs(base_ranks[None]-ranks)<=1,axis=0)
    qs = np.quantile(scores,[.05,.5,.95],axis=0)
    qr = np.quantile(ranks,[.05,.5,.95],axis=0,method="inverted_cdf")
    indices = pd.MultiIndex.from_product([years,REGIONS],names=["year","region"])
    metrics = pd.DataFrame(np.stack([*qs,*qr,top,steadiness],axis=-1).reshape(t*n,8), index=indices,
                           columns=["score_p05","score_p50","score_p95","rank_p05","rank_median","rank_p95",
                                    "top3_frequency","within_one_baseline_rank_frequency"]).reset_index()
    write_table(metrics,out,"mc_intervals")
    write_table(pd.DataFrame(end_below/DRAWS,index=pd.Index(REGIONS,name="region"),columns=domain_names),
                out,"mc_below_median_endpoint",index=True)
    write_table(pd.DataFrame({"region_i":np.array(REGIONS)[i],"region_j":np.array(REGIONS)[k],
                              "mixed_profile_frequency":mixed_count/DRAWS,
                              "qualified_given_arithmetic_minmax":base_mixed_count/comparable,
                              "arithmetic_minmax_draws":comparable}),out,"mc_pair_stability")
    return metrics, ranks


def profile_inference(profile, domain_names, years, out):
    diff, net, gross, mixed = pair_details(profile)
    i,k = np.triu_indices(len(REGIONS),1)
    pairs = pd.DataFrame({"year":np.repeat(years,len(i)), "region_i":np.tile(np.array(REGIONS)[i],len(years)),
                          "region_j":np.tile(np.array(REGIONS)[k],len(years)),
                          "net_gap":net.ravel(),"gross_distance":gross.ravel(),"mixed_signs":mixed.ravel(),
                          "qualifies":qualifies(net,gross,mixed).ravel(),
                          "cancelled_share":np.divide(gross-net,gross,where=gross>TOL,
                                                      out=np.full_like(net,np.nan)).ravel()})
    for j, name in enumerate(domain_names):
        pairs["contribution_"+name] = diff[...,j].ravel()
    assert pairs.cancelled_share.dropna().between(-TOL,1+TOL).all()
    write_table(pairs,out,"pair_details")
    grid = []
    for cut, floor in itertools.product([.025,.05,.1],[.05,.1,.15]):
        counts = qualifies(net,gross,mixed,cut,floor).sum(axis=1)
        grid.extend([year,cut,floor,count,len(i),count/len(i)] for year,count in zip(years,counts))
    write_table(pd.DataFrame(grid,columns=["year","net_max","gross_min","qualified_count","pairs","share"]),
                out,"pair_grid")
    rng = np.random.default_rng(SEED+1)
    dimension = profile.shape[-1]
    n = len(REGIONS)
    null = np.empty((DRAWS,4),dtype=int)
    for draw in range(DRAWS):
        permuted = profile.copy()
        for j in range(1,dimension):
            permuted[:,:,j] = profile[:,rng.permutation(n),j]
        _, pn, pg, pm = pair_details(permuted)
        qualified = qualifies(pn,pg,pm)
        null[draw] = [qualified[-1].sum(),qualified.sum(),pm[-1].sum(),pm.sum()]
    observed = qualifies(net,gross,mixed)
    rows = []
    for idx,(scope,count) in enumerate([("endpoint",observed[-1].sum()),("all_years",observed.sum()),
                                         ("endpoint_mixed",mixed[-1].sum()),("all_years_mixed",mixed.sum())]):
        q = np.quantile(null[:,idx],[.05,.5,.95],method="inverted_cdf")
        rows.append([scope,count,null[:,idx].mean(),*q,(1+np.count_nonzero(null[:,idx]>=count))/(DRAWS+1),DRAWS])
    write_table(pd.DataFrame(rows,columns=["scope","observed_count","null_mean","null_p05","null_median",
                                          "null_p95","upper_tail_plus_one","draws"]),out,"permutation")
    write_table(pd.DataFrame(null,columns=["endpoint_count","all_years_count","endpoint_mixed","all_years_mixed"]),
                out,"permutation_counts")


def gap_sensitivity(profile, domain_names, years, out):
    deviation = profile - np.median(profile,axis=1,keepdims=True)
    records = []
    for offset in range(min(2,len(years))):
        stop = len(years)-offset
        for length in sorted(set(min(stop,x) for x in [3,4,6])):
            current = deviation[stop-1]
            for rate, size in itertools.product([.5,2/3,5/6],[0,.025,.05]):
                gap = deviation[stop-length:stop] < -size - TOL
                required = math.ceil(length*rate)
                hits = gap.sum(axis=0)
                flags = gap[-1] & (hits>=required)
                for i, region in enumerate(REGIONS):
                    for j, domain in enumerate(domain_names):
                        records.append([region,domain,years[stop-length],years[stop-1],length,rate,required,size,
                                        current[i,j],hits[i,j],flags[i,j],
                                        offset==0 and length==min(6,len(years)) and rate==2/3 and size==0])
    write_table(pd.DataFrame(records,columns=["region","domain","start","end","window","frequency",
                      "required_years","minimum_magnitude","endpoint_minus_median","years_below",
                      "flag","baseline_rule"]),out,"gap_sensitivity")
