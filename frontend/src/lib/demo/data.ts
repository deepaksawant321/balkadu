// Demo data for the clickable UI (F2–F6 preview). Everything here will come from the API;
// scores, XP and mastery are computed by the server in the real app (frontend/README).

import type { Band } from "@/lib/skins";

export interface Profile {
  id: string;
  name: string;
  band: Band;
  age?: number;
  role: "adult" | "child";
  initial: string;
  className?: string;
}

export const PROFILES: [Profile, ...Profile[]] = [
  { id: "priya", name: "Priya", band: "18+", role: "adult", initial: "P" },
  { id: "aarav", name: "Aarav", band: "9-12", age: 10, role: "child", initial: "A", className: "Class 5" },
  { id: "meera", name: "Meera", band: "5-8", age: 6, role: "child", initial: "M", className: "Class 1" },
  { id: "riya", name: "Riya", band: "13-17", age: 15, role: "child", initial: "R", className: "Class 9" },
];

export const BAND_LABEL: Record<Band, string> = {
  "5-8": "Little learner · 5–8",
  "9-12": "Explorer · 9–12",
  "13-17": "Teen · 13–17",
  "18+": "Adult",
};

export type Activity =
  | { kind: "mcq"; id: string; prompt: string; options: string[]; answer: number; hint: string; explanation: string; verified?: boolean }
  | { kind: "match"; id: string; prompt: string; pairs: [string, string][] }
  | { kind: "blank"; id: string; prompt: string; before: string; after: string; answers: string[]; hint: string; explanation: string }
  | { kind: "flash"; id: string; prompt: string; cards: { front: string; back: string }[] };

export interface Journey {
  id: string;
  title: string;
  subject: string;
  classTag?: string;
  minutes: number;
  source: "reviewed" | "ai";
  skill: string;
  masteryFrom: number;
  hook: string;
  art: "fractions" | "vaccine" | "plant";
  cards: { title: string; body: string; terms: Record<string, string> }[];
  diagram: { kind: "bar-model" | "flow"; caption: string; notice: string[] };
  practice: Activity[];
  flash: Activity;
  explainPrompt: string;
  explainKeywords: string[];
  next: Rec[];
}

export interface Rec {
  type: "review" | "practise" | "next" | "curiosity";
  title: string;
  reason: string;
  journeyId?: string;
  minutes: number;
}

export const JOURNEYS: Record<string, Journey> = {
  "comparing-fractions": {
    id: "comparing-fractions",
    title: "Comparing fractions",
    subject: "Maths",
    classTag: "Class 5",
    minutes: 12,
    source: "reviewed",
    skill: "Comparing fractions",
    masteryFrom: 48,
    hook: "Your aaji makes one bhakri for you and one for your cousin. You get 1/3 of yours, your cousin gets 1/4. Who got more?",
    art: "fractions",
    cards: [
      {
        title: "A fraction is a share",
        body: "A [[fraction]] tells you how many equal parts you have. In 3/4, the bottom number (the [[denominator]]) says the whole is cut into 4 equal parts. The top number (the [[numerator]]) says you have 3 of them.",
        terms: {
          fraction: "A number that shows equal parts of a whole, like 1/2 or 3/4.",
          denominator: "The bottom number: how many equal parts the whole is cut into.",
          numerator: "The top number: how many of those parts you have.",
        },
      },
      {
        title: "Same top number? Look at the bottom",
        body: "When the numerators match, the fraction with the smaller denominator is bigger. 1/3 is bigger than 1/4 because cutting a bhakri into 3 pieces gives bigger pieces than cutting it into 4.",
        terms: {},
      },
      {
        title: "Same bottom number? Look at the top",
        body: "When the denominators match, the pieces are the same size, so just count them. 3/8 is more than 2/8 because 3 pieces is more than 2 pieces of the same size.",
        terms: {},
      },
      {
        title: "Different everything? Make them match",
        body: "To compare 2/3 and 3/4, find an [[equivalent fraction]] for each with the same denominator: 2/3 = 8/12 and 3/4 = 9/12. Now 9/12 is bigger, so 3/4 is bigger.",
        terms: { "equivalent fraction": "Fractions that look different but show the same amount, like 1/2 and 2/4." },
      },
    ],
    diagram: {
      kind: "bar-model",
      caption: "Two bars of the same length: one cut into 3 parts, one into 4. One part of each is shaded.",
      notice: ["Both bars are the same whole.", "More cuts make each piece smaller.", "So 1/3 covers more of the bar than 1/4."],
    },
    practice: [
      {
        kind: "mcq",
        id: "f1",
        prompt: "Which is bigger: 1/3 or 1/4?",
        options: ["1/3", "1/4", "They are equal"],
        answer: 0,
        hint: "Both have 1 piece. Which whole is cut into fewer, bigger pieces?",
        explanation: "1/3 is bigger. A whole cut into 3 parts has bigger parts than a whole cut into 4.",
        verified: true,
      },
      {
        kind: "mcq",
        id: "f2",
        prompt: "Riya ate 3/8 of a pizza. Sam ate 5/8. Who ate more?",
        options: ["Riya", "Sam", "Both ate the same"],
        answer: 1,
        hint: "The denominators are the same, so the pieces are the same size.",
        explanation: "Sam ate more: 5 pieces is more than 3 pieces of the same size.",
        verified: true,
      },
      {
        kind: "match",
        id: "f3",
        prompt: "Match each fraction to an equal one.",
        pairs: [
          ["1/2", "2/4"],
          ["2/3", "4/6"],
          ["3/4", "6/8"],
        ],
      },
      {
        kind: "blank",
        id: "f4",
        prompt: "Fill in the missing number.",
        before: "2/3 = ",
        after: "/12",
        answers: ["8", "८"],
        hint: "3 × 4 = 12, so multiply the top by 4 too.",
        explanation: "2/3 = 8/12 because both the top and bottom are multiplied by 4.",
      },
      {
        kind: "mcq",
        id: "f5",
        prompt: "Which is the biggest?",
        options: ["2/5", "2/3", "2/7", "2/9"],
        answer: 1,
        hint: "All the numerators are 2. Find the smallest denominator.",
        explanation: "2/3 is the biggest because thirds are the biggest pieces here.",
        verified: false,
      },
    ],
    flash: {
      kind: "flash",
      id: "f6",
      prompt: "Quick cards: can you remember these?",
      cards: [
        { front: "Same numerator: which is bigger?", back: "The one with the smaller denominator." },
        { front: "Same denominator: which is bigger?", back: "The one with the bigger numerator." },
        { front: "2/3 or 3/4?", back: "3/4 (9/12 is more than 8/12)." },
      ],
    },
    explainPrompt: "In your own words: why is 1/3 bigger than 1/4?",
    explainKeywords: ["piece", "part", "bigger", "fewer", "smaller", "cut", "denominator"],
    next: [
      { type: "practise", title: "Equivalent fractions", reason: "Because it's the next step after comparing.", journeyId: "comparing-fractions", minutes: 10 },
      { type: "review", title: "Practise again tomorrow", reason: "Because one more short session will lock this in.", journeyId: "comparing-fractions", minutes: 4 },
    ],
  },
  "how-vaccines-work": {
    id: "how-vaccines-work",
    title: "How do vaccines work?",
    subject: "Science",
    classTag: "Biology",
    minutes: 14,
    source: "reviewed",
    skill: "How vaccines train immunity",
    masteryFrom: 0,
    hook: "Your body has never met the measles virus, yet after one injection it can fight it off for decades. How does it learn without getting sick?",
    art: "vaccine",
    cards: [
      {
        title: "Your body has a defence team",
        body: "The [[immune system]] is a team of cells that find and destroy germs. Some of them, called [[antibodies]], lock onto one specific germ, like a key that fits only one lock.",
        terms: {
          "immune system": "The body's defence network of cells and organs that fights infection.",
          antibodies: "Proteins made by white blood cells that stick to one particular germ and mark it for destruction.",
        },
      },
      {
        title: "Learning takes time",
        body: "The first time a germ arrives, the immune system needs days to build the right antibodies. During that time the germ can make you ill.",
        terms: {},
      },
      {
        title: "A vaccine is a safe rehearsal",
        body: "A vaccine shows the immune system a harmless piece or weakened version of a germ, called an [[antigen]]. The body practises making antibodies, without the illness.",
        terms: { antigen: "A part of a germ that the immune system recognises and responds to." },
      },
      {
        title: "Memory makes you fast",
        body: "After the rehearsal, [[memory cells]] stay in the body. If the real germ ever arrives, they recognise it and respond within hours instead of days.",
        terms: { "memory cells": "Long-lived immune cells that remember a germ and trigger a fast response next time." },
      },
    ],
    diagram: {
      kind: "flow",
      caption: "Vaccine → immune system meets the antigen → antibodies and memory cells → fast defence against the real germ.",
      notice: ["The vaccine itself doesn't fight anything.", "The memory cells are what protect you later.", "The second response is much faster."],
    },
    practice: [
      {
        kind: "mcq",
        id: "v1",
        prompt: "What does a vaccine contain?",
        options: ["Antibodies from another person", "A harmless piece or weakened form of a germ", "Medicine that kills germs", "Vitamins"],
        answer: 1,
        hint: "Think about what the body needs to practise on.",
        explanation: "A vaccine contains an antigen: a harmless part or weakened form of the germ, so the body can practise.",
        verified: true,
      },
      {
        kind: "match",
        id: "v2",
        prompt: "Match each term to what it does.",
        pairs: [
          ["Antigen", "What the body recognises"],
          ["Antibody", "Locks onto one germ"],
          ["Memory cell", "Remembers for next time"],
        ],
      },
      {
        kind: "mcq",
        id: "v3",
        prompt: "Why does a vaccinated person usually not get sick?",
        options: ["The vaccine stays in the blood and kills germs", "Memory cells respond quickly before the germ spreads", "Germs can't enter their body", "They have more blood cells"],
        answer: 1,
        hint: "Compare the first response with the second one.",
        explanation: "Memory cells recognise the germ and trigger a fast response, before it can multiply enough to cause illness.",
        verified: true,
      },
      {
        kind: "blank",
        id: "v4",
        prompt: "Fill in the missing word.",
        before: "Proteins that lock onto one specific germ are called ",
        after: ".",
        answers: ["antibodies", "antibody"],
        hint: "It starts with 'anti'.",
        explanation: "Antibodies are the proteins that stick to one specific germ.",
      },
    ],
    flash: {
      kind: "flash",
      id: "v5",
      prompt: "Quick cards",
      cards: [
        { front: "Antigen", back: "The part of a germ the immune system recognises." },
        { front: "Memory cells", back: "Remember a germ and start a fast response next time." },
      ],
    },
    explainPrompt: "Explain to a friend how a vaccine protects you, in 2–3 sentences.",
    explainKeywords: ["antigen", "antibod", "memory", "practis", "rehears", "immune", "faster", "quick", "harmless", "weak"],
    next: [
      { type: "next", title: "Why do some vaccines need boosters?", reason: "Because you just learned how immune memory works.", minutes: 8 },
      { type: "curiosity", title: "How do antibiotics differ from vaccines?", reason: "Because people often mix them up.", minutes: 10 },
    ],
  },
};

export interface CatalogueItem {
  id: string;
  title: string;
  subject: string;
  classTag?: string;
  minutes: number;
  source: "reviewed" | "ai";
  bands: Band[];
}

export const CATALOGUE: CatalogueItem[] = [
  { id: "comparing-fractions", title: "Comparing fractions", subject: "Maths", classTag: "Class 5", minutes: 12, source: "reviewed", bands: ["9-12", "13-17", "18+"] },
  { id: "how-vaccines-work", title: "How do vaccines work?", subject: "Science", classTag: "Biology", minutes: 14, source: "reviewed", bands: ["13-17", "18+"] },
  { id: "photosynthesis", title: "Photosynthesis: how plants make food", subject: "Science", classTag: "Class 7", minutes: 15, source: "reviewed", bands: ["9-12", "13-17", "18+"] },
  { id: "decimals", title: "What is a decimal?", subject: "Maths", classTag: "Class 5", minutes: 10, source: "reviewed", bands: ["9-12", "13-17"] },
  { id: "monsoon", title: "Why does the monsoon arrive in June?", subject: "Nature", minutes: 9, source: "reviewed", bands: ["9-12", "13-17", "18+"] },
  { id: "forts", title: "Shivaji Maharaj's sea forts", subject: "India", minutes: 11, source: "reviewed", bands: ["9-12", "13-17", "18+"] },
  { id: "compound-interest", title: "Compound interest, simply", subject: "Money", minutes: 12, source: "reviewed", bands: ["13-17", "18+"] },
  { id: "black-holes", title: "What is a black hole?", subject: "Space", minutes: 13, source: "ai", bands: ["13-17", "18+"] },
  { id: "digestion", title: "The journey of food through your body", subject: "Body", classTag: "Class 7", minutes: 12, source: "reviewed", bands: ["9-12", "13-17", "18+"] },
  { id: "upi", title: "How does UPI move money?", subject: "Technology", minutes: 9, source: "ai", bands: ["13-17", "18+"] },
  { id: "states-of-matter", title: "States of matter", subject: "Science", classTag: "Class 6", minutes: 10, source: "reviewed", bands: ["9-12", "13-17"] },
  { id: "food-chains", title: "Food chains in a forest", subject: "Science", classTag: "Class 6", minutes: 9, source: "reviewed", bands: ["9-12"] },
];

export const SUBJECTS = ["Maths", "Science", "Space", "Body", "Money", "Nature", "India", "Technology"] as const;

export interface Skill {
  id: string;
  name: string;
  subject: string;
  chapter: string;
  score: number | null;
  fading?: boolean;
}

export const SKILLS: Skill[] = [
  { id: "s1", name: "Food chains", subject: "Science", chapter: "Living world", score: 88 },
  { id: "s2", name: "Equivalent fractions", subject: "Maths", chapter: "Fractions", score: 64 },
  { id: "s3", name: "Comparing fractions", subject: "Maths", chapter: "Fractions", score: 48 },
  { id: "s4", name: "States of matter", subject: "Science", chapter: "Matter", score: 82, fading: true },
  { id: "s5", name: "Adding fractions", subject: "Maths", chapter: "Fractions", score: null },
  { id: "s6", name: "Place value to lakhs", subject: "Maths", chapter: "Numbers", score: 92 },
  { id: "s7", name: "Water cycle", subject: "Science", chapter: "Matter", score: 55 },
  { id: "s8", name: "Decimals: tenths", subject: "Maths", chapter: "Decimals", score: 30 },
  { id: "s9", name: "Photosynthesis", subject: "Science", chapter: "Living world", score: null },
];

export interface Badge {
  id: string;
  name: string;
  how: string;
  icon: "star" | "bulb" | "compass" | "target" | "heart" | "book" | "sparkles" | "award" | "refresh";
}

export const BADGES: Badge[] = [
  { id: "first-journey", name: "First Journey", how: "Finish your first journey.", icon: "sparkles" },
  { id: "curious", name: "Curious Explorer", how: "Explore 3 different subjects.", icon: "compass" },
  { id: "sharp", name: "Sharp Eye", how: "Get every question right in a journey.", icon: "target" },
  { id: "explainer", name: "Explainer", how: "Score 3 dots on an explain-it-back.", icon: "bulb" },
  { id: "steady", name: "Steady Learner", how: "Meet your weekly goal 3 weeks in a row.", icon: "heart" },
  { id: "master", name: "Skill Master", how: "Master 5 skills.", icon: "star" },
  { id: "reader", name: "Deep Reader", how: "Read every Understand card in 10 journeys.", icon: "book" },
  { id: "comeback", name: "Comeback", how: "Review a fading skill back to mastered.", icon: "refresh" },
];

export const SUGGESTIONS: Record<Band, string[]> = {
  "5-8": [],
  "9-12": ["How do plants drink water?", "What is a decimal?", "Why is the sky blue?", "Shivaji's forts"],
  "13-17": ["Explain photosynthesis for Class 9", "What is a black hole?", "How does UPI work?", "Newton's third law"],
  "18+": ["How do vaccines work?", "Compound interest, simply", "How does UPI move money?", "What causes inflation?"],
};

export interface ChildStats {
  id: string;
  mastered: number;
  journeys: number;
  minutes: number[];
  needsHelp?: string;
  flags: number;
  consent: "active" | "pending";
}

export const CHILD_STATS: Record<string, ChildStats> = {
  aarav: { id: "aarav", mastered: 3, journeys: 5, minutes: [18, 25, 0, 32, 20, 15, 28], needsHelp: "Fractions", flags: 0, consent: "active" },
  meera: { id: "meera", mastered: 2, journeys: 6, minutes: [12, 15, 15, 10, 0, 15, 14], flags: 0, consent: "active" },
  riya: { id: "riya", mastered: 4, journeys: 3, minutes: [40, 0, 35, 22, 45, 30, 0], flags: 1, consent: "active" },
};

export const ACTIVITY_LOG = [
  { day: "Today", items: [{ title: "Comparing fractions", minutes: 12, result: "4 of 5 correct" }] },
  { day: "Yesterday", items: [{ title: "Equivalent fractions", minutes: 10, result: "5 of 5 correct" }, { title: "Food chains in a forest", minutes: 9, result: "Mastered" }] },
  { day: "Fri 27 Nov", items: [{ title: "States of matter: quick review", minutes: 4, result: "3 of 3 correct" }] },
];

export const ADVENTURES = [
  { id: "shapes", title: "Shapes around us", colour: "var(--bk-color-brand-marigold-soft)", art: "shapes" as const },
  { id: "count", title: "Counting mangoes", colour: "var(--bk-color-feedback-success-soft)", art: "mango" as const },
  { id: "animals", title: "Who lives where?", colour: "var(--bk-color-feedback-info-soft)", art: "animals" as const },
];

export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
