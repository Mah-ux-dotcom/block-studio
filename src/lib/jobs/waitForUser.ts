/** Thrown by a driver when the user has to do something first: the job goes back to waiting on the
 * same step instead of failing, and runs that step again when it is approved. */
export class WaitForUser extends Error{}
