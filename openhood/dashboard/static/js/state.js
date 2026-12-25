// What is open on the page, shared by its parts.

export const state = {
  card: null, // the card that is picked: a route or a function
  route: null, // the route that is open on the API page
  run: null, // the last run sent from the API page
  linksLit: false, // a card was clicked: its links stand out
  drawn: null, // what the graph of the API page shows: { run, pos, links, box }
  panel: null, // what the side panel shows
  trail: [], // what it showed before
  openedFrom: null, // the panel and the call the next one is opened from
};

export const cardsById = {}; // every card: a route, a function that ran, a library in between

export const pickedCalls = {}; // the call looked at, per function

// a saved run is looked at, on Runs or Compare; else the one of the API page
export const onSavedRun = () => document.body.classList.contains("rv") || onCompare(),
  onCompare = () => document.body.classList.contains("cv");

export const looked = { run: null, node: null, rid: 0 };

export const lookRun = () => (onSavedRun() ? looked.run : state.run),
  lookNode = () => cardsById[onSavedRun() ? looked.node : state.panel?.node];

export const pickedCallOf = (card) =>
  onCompare()
    ? (comparePage.picks[looked.half]?.nth ?? 0)
    : onSavedRun()
      ? (runsPage.pick?.nth ?? 0)
      : (pickedCalls[card.id] ?? 0);

export const stepsOf = (id, run = lookRun()) => (run ? run.steps.filter((step) => step?.node === id) : []);

export const pickedStep = (card) => {
  const all = stepsOf(card.id);
  return all[Math.min(pickedCallOf(card), all.length - 1)];
};

export const runsPage = {
  runs: [],
  only: "",
  route: 0,
  open: new Set(),
  full: {},
  calls: new Set(),
  tab: {},
  total: 0,
  routes: [],
  more: false,
  timer: 0,
  last: 0,
  shown: null,
  asked: null,
  day: "",
}; // last: the last run saved that is known; shown: the filters of what is on the page

export const comparePage = { d: [], picks: [null, null] };
