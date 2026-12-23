// Keep This Site Awake (studio/01 §9.24): which sites never sleep. Shared by
// the main process (tabs/sleep.ts) and a tab's menu.

/** Sites awake without being asked, until Keep This Site Awake is turned off
 * for them: WhatsApp keeps nothing of where it was when its page goes, so
 * coming back to it started it over, loading screen and all, and no message
 * reached it meanwhile (carpa, 23 December 2026). */
export const awakeByItself = ['web.whatsapp.com']

/** Where a site's choice is kept: the sites turned on, or, for one awake by
 * itself, the ones turned off. */
export const awakeKey = (site: string) => (awakeByItself.includes(site) ? 'tabs.restSites' : 'tabs.awakeSites')

/** Whether an ordinary tab of this site stays awake; `pref` reads a setting. */
export function siteStaysAwake(site: string, pref: (key: string) => unknown): boolean {
  const listed = ((pref(awakeKey(site)) as string[] | undefined) ?? []).includes(site)
  return awakeByItself.includes(site) ? !listed : listed
}
