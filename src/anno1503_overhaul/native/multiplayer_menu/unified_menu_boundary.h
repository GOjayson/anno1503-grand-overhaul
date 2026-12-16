/* The native selector is idle here. Refuse a transition during an active
 * scene start or with a live world, before discarding any local state. */
extern int WorldSettingsNetworkActive(void);
extern int WorldSettingsSinglePlayerIdle(void);
extern int WorldSettingsRestoreNativeSetup(void);
extern void WorldSettingsFinishAttempt(int);
extern int WorldSettingsResetSessionVisibility(void);

__declspec(dllexport) BOOL WINAPI WorldSettingsEnterMultiplayerMenu(void)
{
    if (WorldSettingsNetworkActive() || !WorldSettingsSinglePlayerIdle() ||
        WorldSettingsEnginePatchStatus() != WS_ENGINE_PATCH_COUNT)
        return FALSE;
    AcquireSRWLockExclusive(&wsInstallLock);
    const int idle = wsEngineWorldAbsent();
    ReleaseSRWLockExclusive(&wsInstallLock);
    if (!idle || !WorldSettingsRestoreNativeSetup())
        return FALSE;
    WorldSettingsFinishAttempt(0);
    return WorldSettingsResetSessionVisibility();
}
