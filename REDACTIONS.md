# Redactions in this release

Literal strings identifying the recording device, the camera or the home network were replaced in the released copies only. No registered file (pre-registration, `.sha256`, hashed sample or clip list) was altered; the build aborts if a rule would touch one. Values the counter reads are not affected, which the reproduction check in README.md demonstrates.

| file | replaced | SHA256 original | SHA256 released |
|---|---|---|---|
| `01_Measurement/analysis/ablation/baseline.cell.json` | device measurement root x2; host name x1 | `4c1145d1073c84529c1cd66c8b67733609cdc04c4e29061d486e08acd585a871` | `31de0f24370ae6007057a8b114e8ecb7049449e369f63567c2420a426065387c` |
| `01_Measurement/analysis/ablation/gate_on.cell.json` | device measurement root x2; host name x1 | `96ecb856694f7a2aaa057e48592fd782cb6702c8b243f7eaf871b482810fb0d9` | `0fd9e958650a210b2d01220f726b44f429f2834465576952f706577d6be3612e` |
| `01_Measurement/analysis/ablation/only_FallChecker.cell.json` | device measurement root x2; host name x1 | `da2a3e7aebbe2339e42148006b8f617e41b4dedb49bc662b3de3f45f27107c9a` | `39f0011de93515f0da2b0ed8072c60d633e8f2c449db504d3c82e0fcdde8a33a` |
| `01_Measurement/analysis/ablation/only_HelmetChecker.cell.json` | device measurement root x2; host name x1 | `343ec55736fab1fe37df211f10b518c075c6aff819e7b96562263accf9542fd1` | `f47a41a78e920fd5ad8ecbfd17540fec93ef5162f6d0461317eb6bc1c7a2fec7` |
| `01_Measurement/analysis/ablation/only_IntrusionChecker.cell.json` | device measurement root x2; host name x1 | `f6c50ae22da5bc4b586da66d762eddac59abb0a12757f2791298f2b31b66983a` | `ef876ba6b61e95b8d50daba6e13cfd03f939e2de082668aa250bef4d6985635a` |
| `01_Measurement/analysis/ablation/only_RunningChecker_with_std.cell.json` | device measurement root x2; host name x1 | `b5f1e1c42554628c4c10fa45199a46986bb6d0ed9de995c53f14cd684a1a5a03` | `393b04d01f29ab917dc291c2734ec6710455e6ec5cf23ac4f7e7ed3580b015f2` |
| `01_Measurement/analysis/ablation/only_SmokeFireChecker.cell.json` | device measurement root x2; host name x1 | `5f339b732c1db3916e23b11283cfdfcc56c4863c2208d54006a8efb0c9ac3dc2` | `b8a32e52a2aad94aae10fb3356b1cb7b571c8798c16d57ccaf489b40102ae954` |
| `01_Measurement/analysis/tier0/manifest_rows_closed.csv` | camera LAN address x175 | `b67ae5ba028979d2acb7d72fda489758787c3e2da4adafac9629ba0aba3e7a6f` | `c99a49c1442f37e5c78864f8b49209ae23eb7a8889a006604fc4b9c1b00fd5e1` |
| `01_Measurement/runs/d5s_allocated/pass_params.json` | device measurement root x2 | `1d675576ce38ab70df2f0f579b5bea75c26bf1554ec254d391bd935a5c9a60b1` | `92f84749111dbfe31e33ee0bfe11ff491fd70dfb0d5f571fd2cdcf9266ab5e5f` |
| `01_Measurement/scripts/count_everything.py` | device home directory x1 | `58dc004e2781ad510d7d1effd0ad39f7bb18927f46759e0447fd2779aff25220` | `8a7faaa8d10d936eac9a3d3176bedaccbd525ce61243829e7efc2e6f50db0816` |
| `01_Measurement/scripts/draw_sweep_samples.py` | device measurement root x1 | `17331e9e527e75a62586577fbdc71b3083c01c186bc33c680c81873b8883097c` | `fdf5bdea099836f17be740df68a3748f5f2821054190f4334e87cb2fe8c2987c` |
| `ledger/CLAIM_LEDGER.md` | device measurement root x1; device VPN address x1 | `b49388230e601cb51da1e19d02386f5b6501151ec38306d55f24bdef35511274` | `2b34914cf14a2e13c135eab67646639da84c6f0aaf90a9450a1a716204f412a1` |

## tim-v3 additions

Files added for tim-v3 that carried a local path; replaced in the released copies only.

| file | replaced | SHA256 original | SHA256 released |
|---|---|---|---|
| `scripts/theory_checks/theory_numbers.cpalpha1.json` | local interpreter path x1 | `7eaebb0af4ca3745aee0ff95e952ce876fe3ee1628f459b2215f5a25d01d8464` | `26a5c01ae2966d7342ea8fd73799c4700737bbe48d7e3b00a21c2276a8b47c1c` |
| `scripts/render_silhouette.py` | local dataset root default x1; local dataset root in prose x1 | `f2b19add8bff3c71295cf42c163806c2f45f25bc3a0375334d40a804bbfb1549` | `789adcd937ec17b3d7b2a6cbd502ca04dfba9fd918eee1e6dd9bb09b0c9102fe` |

## tim-v4 additions

Files added or updated for tim-v4; local paths, and in two scripts the names of real site-2 segments, are replaced in the released copies only.
The site-2 registration and its three addenda are **not** redacted, so that their registered hashes hold; by the author's decision they keep one private LAN address of a camera.

| file | replaced | SHA256 original | SHA256 released |
|---|---|---|---|
| `02_Analysis_v4/analysis/a2p_coverage_sim.json` | local project path x3 | `826875d06ad8d97462eeeb3253abb744b37e9cccb50c076f57e7d51d55476e3f` | `541b19573d1d473e7e4955afb9e76268d886f37118f964ce15c7d9a0bde30909` |
| `02_Analysis_v4/analysis/b4_a0_slack.py` | measurement tree default x1 | `e79c633e3556664cd3c6c63743f9aa5d23b4d958af8e5338e0560b30bd108686` | `7caf280b6f7e8fbd921d3613343ae3dc2a5e9379797a6f8ba59572e8969e44b4` |
| `02_Analysis_v4/analysis/b5_dedup_numbers.py` | measurement tree default x1 | `e3464c46ea8cef3bfbef9e47b44fecb9e9d8f3516e2eadecad310ad024bbd3c0` | `41839a9b22dcf9d9e19c9e3701b7c335295deeea95c40bfe6394e6cd65fe75e3` |
| `02_Analysis_v4/analysis/c2_dependence.json` | local project path x5 | `97bc162ab28381556c58911631ae7991566eb56383decf3a2f8ccf92e23ca889` | `34332eb61155e4db1eae5dc2d062e70914ffb2c6cdf94eb08b935081acb096f8` |
| `02_Analysis_v4/analysis/c2_coverage_sim.json` | local project path x3 | `5a02fe63d418a89f1aa073f988b1d7828ca0dc52e360a5eefb5beac36a29e224` | `2c24152d0c3b9c8575761c2a92b0870bd43a8813b4e4d2f199c76bbae7265628` |
| `02_Analysis_v4/analysis/c3_design_effect.json` | local project path x1 | `b587343d304e92808a6ba353ad9129fe3c8f60b8c5cb45202cb8ca2949be5d60` | `afb3badac37e4fb0244b505748f014bbb59ae2af49c9d493171db556bb9f4bf0` |
| `02_Analysis_v4/analysis/c5_site2_pipeline.py` | private site-2 folder x1 | `82f041cb9c5db8e5235c6f6dc7ff55690e2d4fb49de5512dd243b31cc34b5ba6` | `fca06a0aa5d94505c436cc24870d674b37de8e9b90d8944f9d55742d1838aea7` |
| `02_Analysis_v4/analysis/g4_episode_gap.json` | local project path x2 | `4169c7fac1b559de2daea7648a341009e28730008db3c27887a6c2055ea84a4e` | `c1169cda9156f74e73c5b1feeed0a76f99d6f4b181a673a4e82e47d4b38f0342` |
| `02_Analysis_v4/analysis/fig3_onecol.py` | local dataset folder x1 | `bb7b46bae3faada25a9e9e937bdf9a0b2c90160fc87177472b9a2966837675f7` | `71562a1a891e68246909d6573e02f25a8246d71260ca284a133a7354f2e2810d` |
| `02_Analysis_v4/site2/c2_coverage_sim_site2.json` | local project path x2 | `0dbf2d4e1ffd3eb6eae286364fb8838319aee2db132bcee969f02d834dcf2f69` | `d0f29f3076243e62dbc5fd1229f92af5e4bad95c61055c56d460a7da3da7e94e` |
| `02_Analysis_v4/site2/run_unblind.py` | private site-2 folder x1 | `2c58bb27140fda1a3c5604e5b76f60bed4b0b0d9130ec9187daf4c6bde992253` | `f803301a5b21aebb686244009d8032cf6fb2efd1fc7af702102a355caa146d55` |
| `02_Analysis_v4/site2/site2_make_macros.py` | private site-2 folder x1 | `5f13f45f9711218ce49243698bb57004a0057bde5dd15954577077dc6cea3a6d` | `a9d8585177a2543038d9b1e70ef36da4053acd267b3d9fb33c2eee24e81e5d27` |
| `02_Analysis_v4/site2/h1_checks.py` | private site-2 folder x1; segment name or time x9 | `b2b35f350cccca45f3cd37d7c526b0ffe840ec2598036158a9dd2c1f1dcd86f2` | `83c5526a54ca4b2586c4e754c60f129a9996e7fad39ed9803b4f8baa6545876e` |
| `02_Analysis_v4/site2/r2_checks.py` | private site-2 folder x1; local dataset root x1; segment name or time x2 | `f39fbff32b5f994b9aa7ae58d3daf6453c67a452b9394023ff278f0ae6b6ef1e` | `fb674ce1d16524186f11f9b0f1230465fed706d4f049b2d497ef4ddeebb6253f` |
| `scripts/make_figures_alpha.py` | local dataset folder x1 | `3e2339f3aad83103243f70fb0f1bfcc0b53ca8c57f482ca7af69fa7e42bacf87` | `d253610e697b2191d05f9a4d80033317a33f3a3d452705a70028ff8ca268349a` |
