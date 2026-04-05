const personas = {
  gatekeeper: {
    name: "Gatekeeper",
    opening: "Du taler med receptionen. Hvad drejer det sig om?",
    tones: {
      easy: "venlig men travl",
      medium: "afvisende og beskytter kalenderen",
      hard: "skarp, kortfattet og filtrerer alt",
    },
    objections: [
      "Send en mail, så kigger vi på det.",
      "Vi har allerede en leverandør.",
      "Direktøren tager ikke uopfordrede møder.",
    ],
  },
  director: {
    name: "Direktør",
    opening: "Du har 30 sekunder. Hvorfor skal jeg lytte?",
    tones: {
      easy: "nysgerrig men resultatorienteret",
      medium: "utålmodig og skeptisk",
      hard: "direkte og udfordrende",
    },
    objections: [
      "Hvad er ROI i kroner og tid?",
      "Vi har ikke tid til flere initiativer.",
      "Hvorfor ikke bare købe et billigere kursusbibliotek?",
    ],
  },
  training_manager: {
    name: "Uddannelsesansvarlig",
    opening: "Fortæl mig kort, hvordan GoLearn kan løfte kompetencer hos os.",
    tones: {
      easy: "fagligt interesseret",
      medium: "kritisk og kvalitetsbevidst",
      hard: "detaljefokuseret og benchmarker alt",
    },
    objections: [
      "Hvordan sikrer I adoption blandt medarbejderne?",
      "Hvordan adskiller abonnementet sig fra andre e-læringsplatforme?",
      "Hvorfor skal vi tilføje 4-timers blended workshops?",
    ],
  },
};

const difficulties = {
  easy: {
    rounds: 4,
    coachingHint: "Brug værdi + nysgerrigt spørgsmål + konkret CTA.",
  },
  medium: {
    rounds: 5,
    coachingHint: "Håndtér mindst én indvending før du booker næste skridt.",
  },
  hard: {
    rounds: 6,
    coachingHint: "Vær skarp på ROI, tidsforbrug og differentiering.",
  },
};

const scenarioPrompts = {
  meeting: {
    intro:
      "Mål: book et 20-minutters møde om GoLearn abonnement og mulig 4-timers blended workshop.",
    successKeywords: ["møde", "kalender", "tid", "book", "20", "torsdag", "tirsdag"],
  },
  sales: {
    intro:
      "Mål: kvalificér behov og få commitment til pilot eller konkret næste købsskridt.",
    successKeywords: ["pilot", "tilbud", "forslag", "abonnement", "workshop", "næste skridt"],
  },
};

const chat = document.getElementById("chat");
const statusEl = document.getElementById("status");
const scoreEl = document.getElementById("score");
const startBtn = document.getElementById("startBtn");
const chatForm = document.getElementById("chatForm");
const userInput = document.getElementById("userInput");
const difficultySelect = document.getElementById("difficulty");
const personaSelect = document.getElementById("persona");
const scenarioTypeSelect = document.getElementById("scenarioType");

let state = null;

function addMessage(text, sender) {
  const div = document.createElement("div");
  div.className = `msg ${sender}`;
  div.textContent = text;
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
}

function resetSession() {
  chat.innerHTML = "";
  const difficulty = difficultySelect.value;
  const persona = personaSelect.value;
  const scenarioType = scenarioTypeSelect.value;

  state = {
    difficulty,
    persona,
    scenarioType,
    round: 0,
    score: 0,
    maxRounds: difficulties[difficulty].rounds,
    done: false,
  };

  const p = personas[persona];
  const s = scenarioPrompts[scenarioType];

  statusEl.textContent = `${p.name} • ${difficulty.toUpperCase()} • ${s.intro}`;
  scoreEl.textContent = "Score: 0";

  addMessage(
    `${p.name} (${p.tones[difficulty]}): ${p.opening}`,
    "persona"
  );
  addMessage(`Coach-tip: ${difficulties[difficulty].coachingHint}`, "persona");
}

function evaluate(text) {
  const lower = text.toLowerCase();
  let points = 0;

  if (lower.length > 35) points += 1;
  if (/(hvad|hvordan|hvilke|kan jeg spørge)/.test(lower)) points += 1;
  if (/(værdi|udbytte|effekt|roi|resultat|gevinst)/.test(lower)) points += 1;
  if (/(møde|kalender|pilot|næste|tilbud|book)/.test(lower)) points += 1;
  if (/(abonnement|e-læring|workshop|blended|4 timer)/.test(lower)) points += 1;

  const keywords = scenarioPrompts[state.scenarioType].successKeywords;
  if (keywords.some((k) => lower.includes(k))) points += 1;

  if (state.difficulty === "hard" && /(pris|budget|timer|ressourcer)/.test(lower)) {
    points += 1;
  }

  return Math.min(points, 7);
}

function personaReply(userText) {
  const p = personas[state.persona];
  const objection = p.objections[state.round % p.objections.length];
  const q = [
    "Hvilken konkret udfordring løser I først hos os?",
    "Hvordan vil du foreslå næste skridt, så det er nemt for os at sige ja?",
    "Kan du give et eksempel på en kunde med lignende behov?",
  ][state.round % 3];

  if (state.round >= state.maxRounds - 1) {
    const pass = state.score >= Math.ceil(state.maxRounds * 3.5);
    if (pass) {
      return `Det lyder relevant. Lad os tage næste skridt. Opsummér kort agendaen i en mail, og foreslå to tider.`;
    }
    return `Jeg er ikke overbevist endnu. Giv mig en tydeligere forretningsværdi og et konkret forslag til næste skridt.`;
  }

  if (state.difficulty === "easy") {
    return `${objection} ${q}`;
  }

  if (state.difficulty === "medium") {
    return `${objection} Du skal være mere konkret: hvad får vi ud af både abonnement og evt. 4-timers workshop?`;
  }

  return `${objection} Vær præcis på ROI, implementeringstid og hvorfor GoLearn er bedre end alternativer.`;
}

startBtn.addEventListener("click", () => {
  resetSession();
  userInput.focus();
});

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();

  if (!state || state.done) return;

  const text = userInput.value.trim();
  if (!text) return;

  addMessage(text, "user");
  const points = evaluate(text);
  state.score += points;
  state.round += 1;

  scoreEl.textContent = `Score: ${state.score}`;

  const reply = personaReply(text);
  addMessage(reply, "persona");

  if (state.round >= state.maxRounds) {
    state.done = true;
    const goal = Math.ceil(state.maxRounds * 3.5);
    addMessage(
      `Session slut. Du fik ${state.score} point. Mål for bestået: ${goal}. Tryk "Start ny træning" for at prøve igen med anden persona/sværhedsgrad.`,
      "persona"
    );
  }

  userInput.value = "";
  userInput.focus();
});
