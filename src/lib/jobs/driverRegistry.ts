import type { IntegrationId } from "../types";
import type { IntegrationDriver } from "./worker";
const drivers:Partial<Record<IntegrationId,IntegrationDriver>>={};
export function registerIntegrationDriver(id:IntegrationId,driver:IntegrationDriver){drivers[id]=driver;}
export function getIntegrationDriver(id:IntegrationId){return drivers[id];}
export function registeredDrivers(){return Object.keys(drivers) as IntegrationId[];}
