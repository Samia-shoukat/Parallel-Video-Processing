"""Design system: colour, spacing and type tokens and the app's stylesheet.

Palette: soft pastels on a light lavender background. Lavender is the main
colour, with mint, peach and cream as accents.
"""
import streamlit as st

COLORS = {
    "bg": "#F8F6FD", "card": "#FFFFFF", "raised": "#F4F1FB", "primary": "#6C57CE",
    "mint": "#23805F", "peach": "#B65C28", "text": "#2E2A57", "muted": "#6E6991",
    "border": "#E9E4F6", "success": "#23805F", "warning": "#B65C28", "danger": "#C4475A",
    "tint_lavender": "#EEE9FD", "tint_mint": "#E2F5EC", "tint_peach": "#FFEADF",
    "tint_cream": "#FFF5DE",
}
# checked for colour-vision separation on white; bars also carry value labels
MODE_COLORS = {"sequential": "#D9773F", "parallel": "#7C68D9", "distributed": "#2F9E78"}
FONT = "'Segoe UI Variable Display','Nunito','Segoe UI',system-ui,sans-serif"

# Never write markup in this stylesheet (comments included): the sanitiser then
# drops the whole block. A literal percent sign is written twice.
_CSS = """
:root{%(vars)s --r:18px; --gap:.9rem; --shadow:0 8px 24px rgba(88,70,160,.07);}
html,body,.stApp,.stApp p,.stApp label,.stApp button,.stApp input{font-family:%(font)s;}
.stApp{background:var(--bg);}
/* Streamlit floats its header over the scrolling page, so it covered whatever scrolled
   beneath it. Give the header its own row and let only the page below it scroll. */
div:has(> header[data-testid="stHeader"]){display:flex;flex-direction:column;height:100%%;min-height:0;}
header[data-testid="stHeader"]{position:static!important;flex:0 0 auto;height:2.75rem;min-height:2.75rem;
  background:var(--bg);}
[data-testid="stMain"]{flex:1 1 0;height:auto;min-height:0;}
/* Narrow screens: Streamlit positions the page area absolutely so that the menu can slide over
   it. Keep that, and only move its top edge below the header. */
@media (max-width:768px){
  [data-testid="stMain"]{top:2.75rem;bottom:0;height:auto!important;}
}
.block-container{max-width:1400px;padding:.4rem 1.6rem 3rem;}
h1,h2,h3,h4{letter-spacing:-.01em;}
::selection{background:rgba(108,87,206,.35);}
button:focus-visible,a:focus-visible{outline:2px solid var(--primary)!important;outline-offset:2px;}

/* sidebar */
section[data-testid="stSidebar"]{border-right:1px solid var(--border);}
@media (min-width:768px){
  section[data-testid="stSidebar"][aria-expanded="true"]{width:212px!important;min-width:212px!important;max-width:212px!important;}
}
[data-testid="stSidebarHeader"]{padding-bottom:.25rem;}
[data-testid="stSidebarNav"] a{border-radius:10px;padding:.45rem .65rem;margin:2px 0;}
[data-testid="stSidebarNav"] a[aria-current="page"]{background:var(--raised);}
[data-testid="stSidebarNav"] a[aria-current="page"] span{color:var(--text);font-weight:600;}
[data-testid="stSidebarNav"] a[aria-current="page"] [data-testid="stIconMaterial"]{color:var(--primary);}
section[data-testid="stSidebar"] details{border-color:transparent;background:var(--card);}
section[data-testid="stSidebar"] summary p{font-size:.8rem;}
.sys-line{display:flex;align-items:center;gap:.55rem;font-size:.8rem;color:var(--muted);padding:0 .2rem;}
.sys-line b{color:var(--text);font-weight:600;}
.kv{display:flex;justify-content:space-between;gap:.6rem;font-size:.78rem;padding:.18rem 0;}
.kv span:first-child{color:var(--muted);white-space:nowrap;}
.kv span:last-child{font-weight:600;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}

/* panels: borderless surfaces */
[class*="st-key-panel_"]{background:var(--card);border-radius:var(--r);padding:1rem 1.1rem;}
.panel-head{display:flex;align-items:center;justify-content:space-between;gap:.75rem;flex-wrap:wrap;}
.title{font-weight:650;font-size:.9rem;display:flex;align-items:center;gap:.5rem;}
.title .ico{color:var(--primary);}
.sub{color:var(--muted);font-size:.78rem;}

/* top bar */
.topbar{display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;}
.topbar h1{font-size:1.3rem;font-weight:650;margin:0;padding:0;line-height:1.3;}
.topbar .chips{display:flex;gap:.45rem;flex-wrap:wrap;min-width:0;align-items:center;}
.pill{display:inline-flex;align-items:center;gap:.45rem;padding:.28rem .75rem;border-radius:99px;
  background:var(--card);font-size:.77rem;font-weight:600;white-space:nowrap;max-width:100%%;}
.pill .ico{color:var(--muted);}
.dot{flex:none;width:7px;height:7px;border-radius:50%%;background:var(--c);box-shadow:0 0 0 3px color-mix(in srgb,var(--c) 22%%,transparent);}
.tag .ico{vertical-align:-2px;}
.tag{display:inline-block;padding:.08rem .5rem;border-radius:6px;font-size:.73rem;font-weight:600;
  color:var(--c);background:color-mix(in srgb,var(--c) 15%%,transparent);white-space:nowrap;}
.ico{display:inline-block;flex:none;background-color:currentColor;-webkit-mask:center/contain no-repeat;mask:center/contain no-repeat;}
.legend{display:flex;gap:.9rem;flex-wrap:wrap;font-size:.76rem;color:var(--muted);}
.legend span{display:inline-flex;align-items:center;gap:.35rem;}
.legend i{width:9px;height:9px;border-radius:3px;background:var(--c);}
.truncate{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;}

/* buttons */
.stButton button,.stDownloadButton button{border-radius:10px;font-weight:600;min-height:2.5rem;}
.stButton button[kind="primary"],.stDownloadButton button[kind="primary"]{background:var(--primary);border:1px solid var(--primary);}
.stButton button[kind="primary"] *,.stDownloadButton button[kind="primary"] *{color:#FFFFFF;}
.stButton button[kind="primary"]:hover,.stDownloadButton button[kind="primary"]:hover{background:#5B47BA;border-color:#5B47BA;}
.stButton button[kind="primary"]:disabled{background:var(--raised);border-color:var(--raised);}
.stButton button[kind="primary"]:disabled *{color:var(--muted);}
.st-key-start button{min-height:3.1rem;font-size:1rem;}

/* preview */
[data-testid="stFileUploaderDropzone"]{min-height:390px;flex-direction:column;justify-content:center;align-items:center;
  gap:1rem;border:1.5px dashed #CBC1EF;border-radius:var(--r);
  background:radial-gradient(420px 220px at 50%% 45%%,rgba(108,87,206,.09),transparent 70%%),var(--card);}
[data-testid="stFileUploaderDropzone"] > *{flex:0 0 auto!important;height:auto!important;margin:0!important;}
[data-testid="stFileUploaderDropzone"]:hover{border-color:var(--primary);}
video{max-height:340px;background:#EFECF8;border-radius:10px;}
.specs{display:flex;flex-wrap:wrap;gap:1px;background:var(--border);border-radius:10px;overflow:hidden;}
.spec{flex:1 1 80px;background:var(--raised);padding:.55rem .6rem;min-width:0;}
.spec span{display:flex;align-items:center;gap:.35rem;color:var(--muted);font-size:.7rem;}
.spec b{display:block;font-size:.95rem;font-weight:650;margin-top:.1rem;font-variant-numeric:tabular-nums;white-space:nowrap;}

/* operation switches */
[class*="st-key-oprow_"]{background:var(--raised);border-radius:10px;padding:.5rem .7rem;gap:.2rem;}
[class*="st-key-oprow_"] [data-testid="stSlider"]{padding:0 .3rem;}

/* execution mode: three tiles */
.st-key-cfg_mode,.st-key-cfg_mode [data-testid="stRadio"]{width:100%%!important;}
.st-key-cfg_mode [role="radiogroup"]{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.5rem;width:100%%;}
.st-key-cfg_mode [role="radiogroup"] > div{border:1.5px solid transparent;border-radius:12px;background:var(--raised);
  margin:0;height:100%%;position:relative;}
.st-key-cfg_mode [role="radiogroup"] > div:nth-of-type(1){--mode:%(seq)s;}
.st-key-cfg_mode [role="radiogroup"] > div:nth-of-type(2){--mode:%(par)s;}
.st-key-cfg_mode [role="radiogroup"] > div:nth-of-type(3){--mode:%(dis)s;}
.st-key-cfg_mode [role="radiogroup"] > div:hover{border-color:color-mix(in srgb,var(--mode) 55%%,transparent);}
.st-key-cfg_mode [role="radiogroup"] > div:has(input:checked){border-color:var(--mode);
  background:color-mix(in srgb,var(--mode) 17%%,var(--card));}
.st-key-cfg_mode [role="radiogroup"] label{margin:0;cursor:pointer;width:100%%;height:100%%;justify-content:center;
  padding:.7rem .2rem;gap:0;}
.st-key-cfg_mode [role="radiogroup"] label p{display:flex;flex-direction:column;align-items:center;gap:.3rem;
  font-size:.79rem;font-weight:650;text-align:center;}
.st-key-cfg_mode [role="radiogroup"] label p span{color:var(--mode);font-size:1.6rem;line-height:1.1;}
.st-key-cfg_mode [role="radiogroup"] label > div{width:100%%;justify-content:center;gap:0;}
.st-key-cfg_mode [role="radiogroup"] label > div > div:first-child:not(:only-child){display:none;}
.st-key-cfg_mode [role="radiogroup"] > div:has(input:focus-visible){outline:2px solid var(--primary);outline-offset:2px;}

/* metric tiles */
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(var(--min,150px),1fr));gap:var(--gap);}
.metrics.three{grid-template-columns:repeat(3,minmax(0,1fr));}
.metrics.four{grid-template-columns:repeat(4,minmax(0,1fr));}
.metric{border-radius:var(--r);padding:.8rem .95rem;min-width:0;background:var(--card);position:relative;}
.metric.accent{background:linear-gradient(150deg,rgba(108,87,206,.24),rgba(108,87,206,.07));}
.metric .label{display:flex;align-items:center;gap:.45rem;color:var(--muted);font-size:.76rem;font-weight:500;}
.metric .label .ico{color:var(--c,var(--primary));}
.metric .value{font-size:1.6rem;font-weight:650;line-height:1.25;margin-top:.35rem;overflow-wrap:anywhere;
  font-variant-numeric:tabular-nums;}
.metric .value small{font-size:.8rem;font-weight:500;color:var(--muted);margin-left:.25rem;}
.metric .note{color:var(--muted);font-size:.73rem;margin-top:.1rem;}
.meter{height:4px;border-radius:99px;background:var(--raised);margin-top:.45rem;overflow:hidden;}
.meter i{display:block;height:100%%;background:var(--c,var(--primary));}

/* tables */
.table-wrap{overflow-x:auto;border-radius:10px;background:var(--card);}
table.data{width:100%%;border-collapse:collapse;font-size:.81rem;margin:0;}
table.data th{text-align:left;color:var(--muted);font-size:.73rem;font-weight:600;
  padding:.5rem .6rem;border:0;border-bottom:1px solid var(--border);white-space:nowrap;}
table.data td{padding:.46rem .6rem;border:0;border-bottom:1px solid rgba(46,42,87,.07);font-variant-numeric:tabular-nums;}
table.data tr:last-child td{border-bottom:0;}
table.data tbody tr:hover td{background:var(--raised);}
table.data tr.best td{background:rgba(108,87,206,.12);}
table.data tr.best td:first-child{box-shadow:inset 3px 0 0 var(--peach);}
table.data td.num,table.data th.num{text-align:right;white-space:nowrap;}

/* progress */
.live{display:grid;grid-template-columns:auto minmax(0,1fr);gap:1.1rem 1.3rem;align-items:center;
  border-radius:var(--r);padding:1.1rem 1.2rem;background:var(--card);}
.ring{width:108px;height:108px;border-radius:50%%;display:grid;place-items:center;
  background:conic-gradient(var(--primary) calc(var(--p) * 1%%),var(--raised) 0);}
.ring b{display:grid;place-items:center;width:86px;height:86px;border-radius:50%%;background:var(--card);
  font-size:1.45rem;font-weight:650;font-variant-numeric:tabular-nums;}
.stages{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.3rem;margin:.6rem 0;}
.stages span{font-size:.71rem;padding-top:.35rem;border-top:3px solid var(--raised);color:var(--muted);}
.stages span.on{border-color:var(--mint);color:var(--text);font-weight:600;}
.stages span.past{border-color:var(--primary);color:var(--text);}
.chunks{display:flex;gap:3px;flex-wrap:wrap;}
.chunks i{flex:1 1 12px;height:14px;border-radius:3px;background:var(--raised);}
.chunks i.done{background:var(--primary);}
.chunks i.run{background:var(--mint);}
.live .stats{grid-column:1/-1;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.5rem;}
.live .stats div{background:var(--raised);border-radius:10px;padding:.5rem .7rem;font-size:.72rem;color:var(--muted);}
.live .stats b{display:block;font-size:1.05rem;color:var(--text);font-variant-numeric:tabular-nums;}

/* task map: one row per worker, block width = measured seconds */
.taskmap{display:grid;gap:.45rem;}
.taskrow{display:grid;grid-template-columns:minmax(90px,150px) minmax(0,1fr) 48px;gap:.7rem;align-items:center;
  font-size:.75rem;color:var(--muted);}
.track{display:flex;gap:3px;height:24px;}
.track i{display:grid;place-items:center;border-radius:5px;background:var(--c);color:#FFFFFF;font-style:normal;
  font-size:.7rem;font-weight:700;min-width:6px;overflow:hidden;}
.taskrow > b{color:var(--text);text-align:right;font-variant-numeric:tabular-nums;font-weight:600;}

/* empty state */
.empty{text-align:center;padding:2rem 1rem;border-radius:var(--r);background:var(--card);}
.empty .ico{color:var(--mint);}
.empty h3{margin:.55rem 0 .15rem;font-size:.98rem;padding:0;}
.empty p{color:var(--muted);margin:0 auto;font-size:.82rem;}

/* architecture diagrams */
.canvas{border-radius:var(--r);background:var(--card);padding:1.4rem 1.1rem;overflow:hidden;}
.pipe{display:flex;align-items:flex-start;}
.step{flex:0 0 112px;display:flex;flex-direction:column;align-items:center;gap:.45rem;text-align:center;font-size:.79rem;font-weight:600;}
.step small{display:block;color:var(--muted);font-weight:400;font-size:.71rem;}
.orb{width:56px;height:56px;border-radius:18px;display:grid;place-items:center;background:var(--raised);color:var(--c,var(--primary));
  border:1px solid color-mix(in srgb,var(--c,var(--primary)) 45%%,transparent);}
.wire{flex:1 1 20px;height:2px;margin-top:28px;background:linear-gradient(90deg,#D8D1F1,#BDB2E6);position:relative;}
.wire::after{content:"";position:absolute;right:0;top:-3px;border:4px solid transparent;border-left-color:#BDB2E6;border-right:0;}
.stack{display:flex;flex-direction:column;align-items:center;}
.node{display:flex;align-items:center;gap:.55rem;border-radius:12px;padding:.55rem .85rem;background:var(--raised);
  font-size:.82rem;font-weight:650;border:1px solid transparent;min-width:0;justify-content:center;}
.node .ico{color:var(--c,var(--muted));}
.node small{display:block;color:var(--muted);font-weight:400;font-size:.72rem;}
.node.key{border-color:color-mix(in srgb,var(--c) 60%%,transparent);}
.link{position:relative;width:2px;height:24px;background:#CFC6EC;}
.link::after{content:"";position:absolute;left:-3px;bottom:0;border:4px solid transparent;border-top-color:#B3A8E0;border-bottom:0;}
.link.label::before{content:attr(data-label);position:absolute;left:11px;top:3px;white-space:nowrap;font-size:.71rem;color:var(--muted);}
.fan{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));width:100%%;}
.fan > div{position:relative;display:flex;flex-direction:column;align-items:center;padding:0 .3rem;}
.fan > div::before{content:"";position:absolute;top:0;left:0;right:0;height:2px;background:#CFC6EC;}
.fan > div:first-child::before{left:50%%;}
.fan > div:last-child::before{right:50%%;}
.fan .node{width:100%%;height:100%%;}
.fan.up > div::before{top:auto;bottom:0;}
.fan.up .link::after{display:none;}
.machine{width:100%%;border:1px dashed #CBC1EF;border-radius:14px;padding:.7rem;display:flex;flex-direction:column;gap:.5rem;align-items:stretch;}
.machine > em{font-style:normal;font-size:.71rem;color:var(--muted);text-align:center;}
.blocks{display:flex;gap:3px;justify-content:center;margin-top:.35rem;}
.blocks i{width:22px;height:14px;border-radius:3px;background:var(--c);font-style:normal;font-size:.62rem;color:#FFFFFF;
  font-weight:700;display:grid;place-items:center;}
.facts{display:flex;gap:.5rem;flex-wrap:wrap;justify-content:center;margin-top:1rem;}
.lanes{display:grid;gap:.35rem;}
.lane{display:flex;gap:3px;align-items:center;}
.lane b{width:70px;flex:none;font-size:.73rem;color:var(--muted);font-weight:500;}
.lane i{height:22px;border-radius:5px;background:var(--c);display:grid;place-items:center;font-style:normal;
  font-size:.69rem;color:#FFFFFF;font-weight:700;min-width:0;overflow:hidden;white-space:nowrap;}
.formula{border-radius:var(--r);background:var(--card);padding:.85rem 1rem;text-align:center;}
.formula span{display:block;color:var(--muted);font-size:.74rem;}
.formula b{font-size:1.08rem;font-weight:600;color:var(--c);}
.trio{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--gap);}

/* responsive */
@media (max-width:1200px){
  .st-key-row_workspace > [data-testid="stHorizontalBlock"],
  [class*="st-key-row_"] [data-testid="stHorizontalBlock"]{flex-direction:column;}
  [class*="st-key-row_"] [data-testid="stColumn"]{width:100%%!important;flex:1 1 100%%!important;}
}
@media (max-width:1024px){
  .pipe{flex-direction:column;align-items:center;gap:.2rem;}
  .step{flex:none;width:100%%;}
  .wire{flex:none;width:2px;height:18px;margin:0;}
  .wire::after{display:none;}
  .block-container{padding:.4rem 1rem 3rem;}
  .metrics.four{grid-template-columns:repeat(2,minmax(0,1fr));}
}
@media (max-width:760px){
  .metrics.three{grid-template-columns:repeat(2,minmax(0,1fr));}
  .trio{grid-template-columns:minmax(0,1fr);}
  .live{grid-template-columns:minmax(0,1fr);justify-items:center;}
  .live > div:nth-child(2){width:100%%;}
  .live .stats{grid-template-columns:repeat(2,minmax(0,1fr));width:100%%;}
  .fan{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:.5rem;}
  .fan > div::before,.fan .link{display:none;}
}
@media (max-width:460px){
  .metrics.three,.metrics.four{grid-template-columns:minmax(0,1fr);}
  .taskrow{grid-template-columns:70px minmax(0,1fr) 42px;}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important;}}

/* cozy surfaces */
[class*="st-key-panel_"],.metric,.canvas,.formula,.live,.empty{box-shadow:var(--shadow);border:1px solid var(--border);}
h1,.topbar h1{font-family:%(font)s;color:var(--text);}
.topbar h1{font-size:1.55rem;font-weight:700;}
section[data-testid="stSidebar"]{background:var(--card);box-shadow:4px 0 24px rgba(88,70,160,.05);}
[data-testid="stSidebarNav"] a{border-radius:12px;padding:.6rem .75rem;margin:3px 0;}
[data-testid="stSidebarNav"] a[aria-current="page"]{background:var(--tint_lavender);}
[data-testid="stSidebarNav"] a[aria-current="page"] span{color:var(--primary);}
section[data-testid="stSidebar"] details{background:var(--raised);border-radius:12px;}
.pill{background:var(--card);border:1px solid var(--border);}
.stButton button,.stDownloadButton button{border-radius:12px;}
.stButton button[kind="primary"],.stDownloadButton button[kind="primary"]{box-shadow:0 6px 16px rgba(108,87,206,.25);}
.stButton button[kind="primary"]:disabled{box-shadow:none;}
video{border-radius:14px;}

/* pastel tiles: lavender, mint, peach, cream in turn */
.metric:nth-child(4n+1){--tone:var(--tint_lavender);--c:var(--primary);}
.metric:nth-child(4n+2){--tone:var(--tint_mint);--c:var(--mint);}
.metric:nth-child(4n+3){--tone:var(--tint_peach);--c:var(--peach);}
.metric:nth-child(4n+4){--tone:var(--tint_cream);--c:#8F6B14;}
.metric,.metric.accent{background:var(--tone);border-color:transparent;padding:.95rem 1.05rem;}
.metric .label .ico{box-sizing:content-box;padding:0;}
.metric .label{color:var(--text);opacity:.82;}
.metric .value{color:var(--text);font-weight:700;}
.meter{background:rgba(255,255,255,.75);}

/* dashboard */
.hello h1{font-size:1.85rem;font-weight:750;margin:0;padding:0;}
.hello p{color:var(--muted);margin:.15rem 0 0;}
.st-key-hero{background:linear-gradient(120deg,var(--tint_lavender),#F6F1FF 55%%,var(--tint_peach));
  border:1.5px dashed #CBC1EF;border-radius:22px;padding:1.4rem 1.6rem;}
.st-key-hero [data-testid="stFileUploaderDropzone"]{min-height:0;background:var(--card);border-width:1px;
  padding:1.1rem;gap:.6rem;}
.hero-title{display:flex;align-items:center;gap:1rem;}
.hero-title .bubble{width:58px;height:58px;border-radius:18px;background:var(--card);color:var(--primary);
  display:grid;place-items:center;box-shadow:var(--shadow);flex:none;}
.hero-title b{font-size:1.25rem;display:block;}
.hero-title span.sub{font-size:.86rem;}
.run{display:grid;grid-template-columns:52px minmax(0,1fr) auto auto;gap:.8rem;align-items:center;}
.run img,.run .noimg{width:52px;height:38px;border-radius:9px;object-fit:cover;background:var(--tint_lavender);
  display:grid;place-items:center;color:var(--primary);}
.run b{font-size:.86rem;display:block;}
.run small{color:var(--muted);font-size:.73rem;display:block;}
.run .time{font-weight:650;font-size:.85rem;font-variant-numeric:tabular-nums;}
[class*="st-key-recent_"]{border-top:1px solid var(--border);padding-top:.55rem;}
[class*="st-key-recent_"] [data-testid="stHorizontalBlock"]{flex-direction:row!important;flex-wrap:nowrap;align-items:center;}
[class*="st-key-recent_"] [data-testid="stColumn"]{min-width:0!important;width:auto!important;}
[class*="st-key-recent_"] [data-testid="stColumn"]:first-child{flex:1 1 auto!important;}
[class*="st-key-recent_"] [data-testid="stColumn"]:last-child{flex:0 0 76px!important;}
[class*="st-key-recent_"] button{min-height:2rem;}
@media (max-width:560px){
  .run{grid-template-columns:minmax(0,1fr) auto;}
  .run img,.run .noimg,.run > .tag{display:none;}
}
@media (max-width:460px){
  .metrics.four{grid-template-columns:repeat(2,minmax(0,1fr));}
}
"""


def inject() -> None:
    variables = "".join(f"--{name}:{value};" for name, value in COLORS.items())
    st.html("<style>" + _CSS % {
        "vars": variables, "font": FONT, "seq": MODE_COLORS["sequential"],
        "par": MODE_COLORS["parallel"], "dis": MODE_COLORS["distributed"]} + "</style>")


def hide_stale() -> None:
    """While a job runs, Streamlit still shows (faded) elements of the previous
    screen below the progress card. Call this only during a run."""
    st.html('<style>[data-testid="stMain"] [data-stale="true"],[class*="st-key-results_area"]'
            '{display:none!important}</style>')
