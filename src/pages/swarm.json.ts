import { cases, link } from "../lib";
import { swarmItem } from "../swarm-data.mjs";

export const GET = () =>
  Response.json(cases.map((c) => swarmItem(c, link(c.id))));
