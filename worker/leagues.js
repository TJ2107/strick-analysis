import { ESPN_LEAGUE_IDS } from "./espn-league-ids.js";

export { ESPN_LEAGUE_IDS };

export const LEAGUE_IDS_PER_SCHEDULE_GROUP = 6;

const LEAGUE_ID_SET = new Set(ESPN_LEAGUE_IDS);

const COUNTRY_CONFEDERATIONS = {
  afc: "AFC",
  aff: "AFC",
  arg: "CONMEBOL",
  aus: "AFC",
  aut: "UEFA",
  bel: "UEFA",
  bol: "CONMEBOL",
  bra: "CONMEBOL",
  caf: "CAF",
  campeones: "CONCACAF",
  can: "CONCACAF",
  chi: "CONMEBOL",
  chn: "AFC",
  col: "CONMEBOL",
  concacaf: "CONCACAF",
  conmebol: "CONMEBOL",
  crc: "CONCACAF",
  den: "UEFA",
  ecu: "CONMEBOL",
  eng: "UEFA",
  esp: "UEFA",
  fra: "UEFA",
  ger: "UEFA",
  gre: "UEFA",
  gua: "CONCACAF",
  hon: "CONCACAF",
  ind: "AFC",
  isr: "UEFA",
  ita: "UEFA",
  jpn: "AFC",
  ksa: "AFC",
  mex: "CONCACAF",
  ned: "UEFA",
  nor: "UEFA",
  par: "CONMEBOL",
  per: "CONMEBOL",
  por: "UEFA",
  rsa: "CAF",
  rus: "UEFA",
  sco: "UEFA",
  slv: "CONCACAF",
  sui: "UEFA",
  swe: "UEFA",
  tur: "UEFA",
  uru: "CONMEBOL",
  usa: "CONCACAF",
  ven: "CONMEBOL",
};

const CONFEDERATIONS = ["uefa", "caf", "afc", "concacaf", "conmebol", "ofc"];

export function isEspnLeagueId(leagueId) {
  return LEAGUE_ID_SET.has(leagueId);
}

export function groupLeagueIds(leagueIds = ESPN_LEAGUE_IDS) {
  const groups = [];
  for (let offset = 0; offset < leagueIds.length; offset += LEAGUE_IDS_PER_SCHEDULE_GROUP) {
    groups.push(leagueIds.slice(offset, offset + LEAGUE_IDS_PER_SCHEDULE_GROUP));
  }
  return groups;
}

export function getConfederation(leagueId) {
  const parts = String(leagueId ?? "").toLowerCase().split(".");
  const explicitConfederation = CONFEDERATIONS.find((value) => parts.includes(value));
  if (explicitConfederation) {
    return explicitConfederation.toUpperCase();
  }
  return COUNTRY_CONFEDERATIONS[parts[0]] ?? "International";
}
