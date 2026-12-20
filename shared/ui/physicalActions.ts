/** One rule for every physical control in this local software build.
 * Telemetry, an address, an administrator role or an approval cannot grant
 * motion authority. The backend independently rejects physical operations.
 */
export function physicalActionState():{enabled:false;reason:string}{
 return {enabled:false,reason:'Physical robot operation is disabled in this build.'};
}
