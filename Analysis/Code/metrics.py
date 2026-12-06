"""Measurement and diagnostic functions shared by the two analyses."""
import numpy as np
import pandas as pd
from scipy.stats import rankdata


REGIONS = sorted("Beijing Tianjin Shanghai Jiangsu Zhejiang Guangdong Sichuan Chongqing Shaanxi".split())
TOL = 1e-12
CLOSE = .05
GROSS = .10


def normalized(frame, direction):
    values = frame.to_numpy(float) * np.asarray(direction)
    spans = np.ptp(values, axis=0)
    if np.any(spans == 0) or not np.isfinite(values).all():
        raise ValueError("Each scored series must be finite and have between-row variation.")
    return [(values - values.min(axis=0)) / spans,
            (rankdata(values, axis=0, method="average") - 1) / (len(values) - 1)]


def write_table(frame, folder, name, index=False):
    frame.to_csv(folder / f"{name}.csv", index=index, float_format="%.12g", lineterminator="\n")


def diagnostics(frame, out, prefix):
    within = frame - frame.groupby(level="year").transform("mean")
    diagnostics_rows = []
    axes = []
    for mode, block in [("pooled", frame), ("year_demeaned", within)]:
        write_table(block.corr().rename_axis("indicator"), out, f"{prefix}_correlation_{mode}", index=True)
        varying = block.std() > TOL
        standardized = (block.loc[:,varying]-block.loc[:,varying].mean())/block.loc[:,varying].std()
        singular = np.linalg.svd(standardized,compute_uv=False)
        fractions = singular**2/np.sum(singular**2)
        axes.extend([mode,k+1,f] for k,f in enumerate(fractions))
        for col in block:
            y = block[col].to_numpy()
            other = block.drop(columns=col).to_numpy()
            design = np.column_stack([np.ones(len(block)), other])
            residual = y - design @ np.linalg.lstsq(design, y, rcond=None)[0]
            total = np.square(y-y.mean()).sum()
            residual_ss = residual @ residual
            vif = np.nan if total == 0 else (np.inf if residual_ss < 1e-14*total else total/residual_ss)
            diagnostics_rows.append([col, mode, vif])
    result = pd.DataFrame(diagnostics_rows, columns=["indicator", "transform", "vif"])
    write_table(result, out, f"{prefix}_vif")
    write_table(pd.DataFrame(axes,columns=["transform","component","variance_share"]),out,f"{prefix}_pca_spectrum")
    return result


def pair_details(profile):
    """Last two axes index regions and domains. Domain weights are equal."""
    n, d = profile.shape[-2:]
    i, k = np.triu_indices(n, 1)
    diff = (profile[..., i, :] - profile[..., k, :]) / d
    net = np.abs(diff.sum(axis=-1))
    gross = np.abs(diff).sum(axis=-1)
    mixed = (diff.max(axis=-1) > TOL) & (diff.min(axis=-1) < -TOL)
    return diff, net, gross, mixed


def qualifies(net, gross, mixed, cut=CLOSE, floor=GROSS):
    return mixed & (net <= cut + TOL) & (gross >= floor - TOL)


def unit_checks():
    """Closed-form checks use an independently calculated small example."""
    x = pd.DataFrame([[2, 3], [4, 2], [6, 1]])
    mm, ranks = normalized(x, [1, -1])
    expected = np.array([[0, 0], [.5,.5], [1,1]])
    np.testing.assert_allclose(mm, expected)
    np.testing.assert_allclose(ranks, expected)
    example = np.array([[.8,.2], [.3,.5], [.0,.0]])
    diff, net, gross, mixed = pair_details(example)
    np.testing.assert_allclose(diff[0], [.25,-.15])
    np.testing.assert_allclose([net[0],gross[0],1-net[0]/gross[0]], [.10,.40,.75])
    assert mixed[0] and abs(net.mean() - (0.1+0.5+0.4)/3) < TOL
    assert not qualifies(net, gross, mixed)[0] and qualifies(net, gross, mixed, .10, .4)[0]
    np.testing.assert_allclose(np.mean(np.sqrt([0,1]))**2, .25)
