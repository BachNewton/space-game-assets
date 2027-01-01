"""What the trade goods and containers know about each culture. Colors are linear, as in the ships' build scripts."""
# hull: main tone, second: second tone, accent: fittings or stripe, light: signature light. wear and dirt: 0 to 1 (universe-guide.md, "Wear belongs to the culture")
CULTURES = {
    "human": dict(hull=(.45, .48, .52), second=(.022, .070, .17), accent=(.46, .27, .13), light=(.10, .32, 1.0), wear=.25, dirt=.18),
    "marowen": dict(hull=(.62, .56, .45), second=(.36, .25, .15), accent=(.72, .33, .03), light=(1.0, .45, .07), wear=.28, dirt=.22),
    "oshene": dict(hull=(.045, .045, .047), second=(.22, .205, .18), accent=(.62, .50, .30), light=(.90, .80, .58), wear=.10, dirt=.08),
    "selvane": dict(hull=(.022, .014, .032), second=(.085, .022, .065), accent=(.38, .38, .41), light=(1.0, .15, .42), wear=.12, dirt=.10),
    "brannoc": dict(hull=(.030, .028, .027), second=(.17, .018, .013), accent=(.52, .32, .10), light=(1.0, .14, .02), wear=.75, dirt=.60),
    "pellin": dict(hull=(.12, .34, .33), second=(.62, .16, .09), accent=(.55, .34, .05), light=(.05, .72, .80), wear=.85, dirt=.65),
    "ombrey": dict(hull=(.16, .012, .026), second=(.66, .56, .40), accent=(.66, .42, .12), light=(.90, .53, .08), wear=.04, dirt=.04),
    "hallin": dict(hull=(.66, .70, .72), second=(.10, .13, .16), accent=(.72, .085, .055), light=(1.0, .27, .22), wear=.45, dirt=.30),
    "stelk": dict(hull=(.27, .27, .255), second=(.085, .095, .035), accent=(.50, .25, .02), light=(.64, .74, .10), wear=.55, dirt=.50),
    "amarit": dict(hull=(.36, .11, .05), second=(.035, .035, .13), accent=(.72, .47, .13), light=(1.0, .36, .06), wear=.60, dirt=.40),
    "lorune": dict(hull=(.075, .125, .050), second=(.62, .56, .42), accent=(.42, .20, .10), light=(.52, .35, 1.0), wear=.30, dirt=.20),
    "kesh": dict(hull=(.16, .17, .15), second=(.045, .05, .045), accent=(.38, .48, .05), light=(.57, .87, .07), wear=.55, dirt=.40),
    "joined": dict(hull=(.80, .81, .83), second=(.62, .64, .68), accent=(.72, .73, .76), light=(.90, .92, 1.0), wear=.0, dirt=.0),
    "none": dict(hull=(.20, .22, .23), second=(.05, .05, .055), accent=(.50, .30, .04), light=(.9, .9, .9), wear=.5, dirt=.4),
}
