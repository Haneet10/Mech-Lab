// content.js — all the writing in the playground lives here, so it can be
// edited without touching any code. Plain text, plus <b>, <i> and <code>.
//
// Per module:
//   purpose   the everyday problem the module answers
//   approach  the decisions behind it, and why
//   result    how to read what comes out
//   source    where the formulas come from

export const NOTES = {
  beams: {
    purpose: "Shelves, brackets, bridges, robot arms: anything that spans a gap and carries weight is a beam. Before building one you want to know two things. Will it break, and will it sag too much?",
    approach: [
      "Closed-form Euler-Bernoulli equations instead of a finite element model. They're exact for slender beams, they run instantly, and every number traces back to one textbook equation you can check by hand.",
      "Strength and stiffness are reported separately, because a beam can be strong enough and still sag too much to use. The reading compares the sag with the common span/360 limit.",
      "Sections and materials are inputs rather than hard-coded, so the same function covers a steel bar, an aluminium tube or a nylon rod.",
    ],
    result: "Stress is compared against the material's yield strength to give the safety factor. Deflection is the sag at the worst point. The shear and moment diagrams show where along the beam the load is felt most.",
    source: "Hibbeler, Mechanics of Materials: beam deflection tables",
  },
  stress: {
    purpose: "Real parts are rarely loaded one way at a time. A shaft can be bent and twisted together. This module combines everything acting at one point and answers one question: will the material yield there?",
    approach: [
      "Principal stresses come from the Mohr's circle relations, so the diagram you see is the same math the code runs.",
      "Von Mises is the pass/fail check because it predicts yielding in ductile metals best. Tresca is shown alongside as the more conservative check.",
      "The principal angle is solved with atan2, not atan, so it stays correct in every quadrant and when σx equals σy.",
    ],
    result: "σ₁ and σ₂ are the largest pull and push at that point. Von Mises turns the whole stress state into one number to compare with the yield strength.",
    source: "Hibbeler; Beer & Johnston, Mechanics of Materials: plane stress",
  },
  gears: {
    purpose: "Motors spin fast with little torque, and most machines want the opposite. A gear train trades one for the other. This module follows the speed and torque through every shaft.",
    approach: [
      "The train is modelled stage by stage, with each driven gear sharing a shaft with the next driver, the same way a real reducer is built.",
      "Efficiency compounds per mesh rather than being applied once, because losses stack up in multi-stage gearboxes.",
      "Centre distance comes out of the gear module, so the result is a layout you could actually machine.",
    ],
    result: "The overall ratio is the product of the stage ratios. Output speed is divided by it, and output torque is multiplied by it, minus the losses.",
    source: "Standard spur-gear relations (Shigley's Mechanical Engineering Design)",
  },
  thermal: {
    purpose: "Heat makes parts grow. Rails buckle, bolts loosen, and buildings lose energy through their walls. This module covers both sides: how parts move with temperature, and how heat moves through them.",
    approach: [
      "Free expansion and clamped stress are shown side by side, because the same temperature change is harmless or dangerous depending only on whether the part can move.",
      "The clamped stress (E·α·ΔT) doesn't depend on length, which surprises most people, so the chart plots it against ΔT alone.",
      "Heat loss treats the wall and the outside air film as resistances in series, the standard way to stack layers.",
    ],
    result: "ΔL is how far a free bar grows. The clamped stress is what it pushes with if it can't grow. For walls, q is the heat lost per second, in watts.",
    source: "Hibbeler, Mechanics of Materials · Fourier's law and Newton's law of cooling",
  },
  bearings: {
    purpose: "Every rotating machine rides on bearings, and they wear out. This module predicts how long one will last, and which one to order when it won't last long enough.",
    approach: [
      "Uses the ISO 281 basic rating life, the same method bearing catalogues are built on, with exponent 3 for ball bearings and 10/3 for rollers.",
      "Solves the problem in both directions, life from rating and rating from life, because in practice you start from the life you need and go shopping.",
      "Plotted on log scales so the power law shows as a straight line.",
    ],
    result: "L10 is the life that 90% of identical bearings will reach. The required rating is the minimum C to look for in a catalogue.",
    source: "ISO 281 basic rating life",
  },
  buckling: {
    purpose: "A long, thin column can fail far below its material strength by suddenly bowing sideways. Think of a ruler pushed from both ends. This module finds the load where that happens.",
    approach: [
      "Picks between the Euler and Johnson formulas automatically at the transition slenderness, since Euler alone overestimates the strength of short columns.",
      "Uses the weak-axis moment of inertia, because a column always buckles about its weakest direction.",
      "End conditions map to the effective length factor K, so the same function covers a flagpole, a pinned strut or a fixed post.",
    ],
    result: "The critical load is where the column fails. The chart shows which regime it sits in and how close the applied load gets.",
    source: "Shigley's Mechanical Engineering Design, Ch. 4 (Columns)",
  },
  fatigue: {
    purpose: "Most broken machine parts don't snap from one big load. They crack slowly under a load that goes up and down millions of times, at a stress well below what a tensile test says the metal can take. This module checks whether a part will ever crack, and if so, when.",
    approach: [
      "Starts from the lab endurance limit (half the tensile strength for steel) and knocks it down with the five Marin factors for surface finish, size, type of loading, temperature and reliability, because a real part is never as good as a polished test bar.",
      "Turns any stress cycle into its alternating and mean parts, then plots it on a Haigh diagram against all four classic failure lines at once. Goodman is the usual design choice; Gerber and ASME elliptic track test data more closely; Soderberg is the most cautious.",
      "Checks first-cycle yield (the Langer line) separately, because a part can pass the fatigue check and still bend permanently the first time it is loaded.",
      "When the part won't last forever, the mean stress is folded into an equivalent fully reversed stress and the life is read off the Basquin S-N line between 10³ and 10⁶ cycles.",
    ],
    result: "Points under the blue line last forever; the dashed line from the origin shows how far the load could grow before the part cracks. On the S-N chart, the orange marker is the predicted life.",
    source: "Budynas & Nisbett, Shigley's Mechanical Engineering Design, 10th ed., Ch. 6. Tests reproduce Examples 6-2 and 6-10.",
  },
  shafts: {
    purpose: "Every motor, gearbox and conveyor turns on a shaft. It has to carry a bending load that flips direction every revolution and the torque it transmits, for billions of revolutions, without cracking, yielding or whirling. This module sizes one.",
    approach: [
      "Uses the DE-Goodman family of shaft equations: von Mises combines bending and torsion, and a fatigue failure line handles the mix of reversing bending and steady torque.",
      "The endurance limit depends on the diameter through the size factor, so the minimum diameter is found by iterating d → Se(d) → d until it settles. The chart redraws Se at every diameter for the same reason.",
      "Fatigue and first-cycle yield are both checked and the lower one governs, because a stubby shaft with a big torque can yield before it ever fatigues.",
      "The first critical speed combines Rayleigh's method for the gear with the shaft's own mass using Dunkerley's equation, the way Shigley recommends for a quick, slightly conservative estimate.",
    ],
    result: "The blue curve is the safety factor for every diameter; where it crosses the orange target line is the smallest shaft that works. The speed strip below shows how close the running speed gets to the whirl speed.",
    source: "Budynas & Nisbett, Shigley's Mechanical Engineering Design, 10th ed., Ch. 7. Tests reproduce Examples 7-1 and 7-5.",
  },
  springs: {
    purpose: "Valves, clutches, latches and suspension all rely on a coil spring pushing back with the right force, millions of times, without sagging, snapping or bowing sideways. This module checks one from its wire, diameter, coil count and length.",
    approach: [
      "Treats the coil as a twisted wire: the rate comes from the shear modulus, and the peak stress on the inside of each coil uses the Bergsträsser factor for curvature and direct shear.",
      "Wire strength depends on its diameter (thinner wire is drawn harder), so it uses the Sut = A / dᵐ fits for six standard spring wires, with torsional yield as a fraction of that.",
      "Fatigue uses Zimmerli's data for spring steel, which is independent of wire size and strength, through the Gerber, Goodman or Sines criterion on the load line from the installed force.",
      "Buckling uses the critical-deflection formula for the chosen seats, and the surge frequency the first natural frequency of the active coils.",
    ],
    result: "The drawing is to scale at four lengths: free, installed, working and solid. Below, the operating stroke sits on the force-deflection line, with the yield force and the buckling point marked if they fall in range.",
    source: "Budynas & Nisbett, Shigley's Mechanical Engineering Design, 10th ed., Ch. 10. Tests reproduce Examples 10-1 and 10-4.",
  },
  joints: {
    purpose: "Flanges, cylinder heads and machine frames are held together by preloaded bolts. Tightened properly, a bolt barely notices the load trying to pull the joint apart; tightened too little, it carries all of it and fails in fatigue. This module shows why.",
    approach: [
      "Bolt stiffness adds the unthreaded shank and the threaded length in series, with the thread length from the ISO rule for the chosen bolt length.",
      "Member stiffness uses 30° pressure cones from each bearing face, split into frusta wherever they cross into a different plate or washer, and compares the result with Wileman's finite-element fit.",
      "The joint constant C decides how much of the external load reaches the bolt. Yield, load factor, separation and Goodman fatigue are all checked, and the lowest governs.",
      "Preload comes from a percentage of the proof load or from the tightening torque through T = K·Fi·d.",
    ],
    result: "The section is drawn to scale with the pressure cones shaded. The joint diagram shows the bolt and plate springs meeting at the preload, and how the external load P splits between them.",
    source: "Budynas & Nisbett, Shigley's Mechanical Engineering Design, 10th ed., Ch. 8 (Tables 8-1, 8-11, 8-15, 8-17).",
  },
  materials: {
    purpose: "Every calculation needs material properties. Instead of retyping them each time, the toolkit keeps one database that every module reads from.",
    approach: [
      "Each material is defined once, in SI units, and looked up by name everywhere else, so a correction fixes every module at the same time.",
      "The chart uses log scales in the style of an Ashby chart, so plastics and titanium fit on the same axes.",
      "Strength and stiffness per kilogram are included, because for anything that moves or flies those matter more than raw strength.",
    ],
    result: "Points further up and to the left are strong for their weight. Pick a material here, then use it in any other module.",
    source: "Typical handbook values (MatWeb, ASM). Confirm against a data sheet for real designs.",
  },
  units: {
    purpose: "Datasheets come in psi, drawings in mm and suppliers in lbf. Mixing them up is one of the easiest ways to get an answer that's off by a factor of a thousand.",
    approach: [
      "Each unit stores one number, its size in SI, and every conversion goes through SI. That means n entries instead of n² conversion pairs.",
      "Temperature gets its own path through Celsius, since its scales have offsets, not just multipliers.",
      "Unknown units raise a clear error listing the options, instead of failing silently.",
    ],
    result: "The table converts the value into every unit in the category at once. Click a row to make it the target.",
    source: "Exact SI definitions (1 in = 25.4 mm, 1 lbf = 4.448 N …)",
  },
};

// Where each module's formulas and textbook checks are written up: anchors
// in docs/theory.md and docs/validation.md (GitHub heading slugs).
export const DOCS = {
  beams: { theory: "beam-calculator", validation: "beams" },
  stress: { theory: "stress-analysis", validation: "stress" },
  gears: { theory: "gear-ratio", validation: "gears" },
  thermal: { theory: "thermodynamics", validation: "thermal" },
  bearings: { theory: "bearing-life-iso-281", validation: "bearings" },
  buckling: { theory: "column-buckling", validation: "buckling" },
  fatigue: { theory: "fatigue", validation: "fatigue" },
  shafts: { theory: "shafts", validation: "shafts" },
  springs: { theory: "springs", validation: "springs" },
  joints: { theory: "bolted-joints", validation: "bolted-joints" },
  materials: { theory: "notes-on-assumptions" },
  units: { validation: "units" },
};

// The About page. Edit freely: the layout adapts to however many sections
// and items you add.
export const ABOUT = {
  title: "Why I built Mech Lab",
  lede: "As a mechanical engineering student at the University of Waterloo, I kept solving the same hand calculations over and over: beam deflections, gear ratios, bearing life. Mech Lab is those calculations written once, tested properly, and made fast enough to explore.",
  sections: [
    {
      heading: "The problem",
      body: "Hand calculations are slow and easy to get wrong, and a spreadsheet hides its formulas in cells. I wanted something in between: real code, readable formulas, and answers I could trust because every one is checked against a worked example.",
    },
    {
      heading: "Decisions",
      items: [
        ["Closed-form equations, not FEA", "Exact for the standard cases, instant to run, and every result traces back to one textbook equation."],
        ["One shared materials database", "Every module looks up properties by name, so a material is defined once and fixed once."],
        ["Tested against hand calculations", "Each formula's test compares with a value worked out by hand, not just a check that the code runs."],
        ["Pure Python core", "No heavy dependencies for the maths, which is what lets this page run the real package in your browser."],
      ],
    },
    {
      heading: "How this page works",
      body: "The calculator panels run the actual mech_toolkit Python package, unchanged, inside your browser through Pyodide (CPython compiled to WebAssembly). Nothing is sent to a server. Each panel also shows the exact Python call, so any result can be reproduced from a terminal.",
    },
    {
      heading: "Verification",
      items: [
        ["Automated tests", "pytest suite, run by GitHub Actions on Python 3.10 to 3.13 for every change."],
        ["Reference values", "Formulas checked against standard texts (Hibbeler, Beer & Johnston, Shigley) and ISO 281."],
        ["Same code everywhere", "The site deploys straight from the repository, so the page always matches the package."],
      ],
    },
  ],
  links: [
    ["Source code", "https://github.com/Haneet10/Mech-Lab"],
    ["Formula reference", "https://github.com/Haneet10/Mech-Lab/blob/main/docs/theory.md"],
    ["Validation against textbooks", "https://github.com/Haneet10/Mech-Lab/blob/main/docs/validation.md"],
    ["Truss Lab", "https://haneet10.github.io/Truss-Lab/"],
  ],
};
