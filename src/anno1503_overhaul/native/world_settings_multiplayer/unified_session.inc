/* Called at a verified menu boundary with no live World. Keep the queued
 * renderer copies under the existing native end-of-frame retirement rule. */
int WorldSettingsResetSessionVisibility(void)
{
    DWORD owner = (DWORD)InterlockedCompareExchange(&wsMultiplayerVisibilityThread, 0, 0);
    if ((owner && owner != GetCurrentThreadId()) || wsMemoryInGameLoadBusy ||
        wsMemoryLoad.data || wsMemoryLoad.file || wsMemorySaveBusy ||
        wsVisibilityDrawContext || wsVisibilityRenderBusy || wsVisibilityMapRefreshBusy ||
        wsChartReadTLS || !wsChartTake())
        return 0;
    wsChartCoreFree(&wsChartActive);
    wsChartCoreFree(&wsChartStaged);
    wsChartCoreFree(&wsChartFresh);
    wsChartWorldBinding = wsChartFreshBinding = 0;
    wsChartMultiplayerGeneration = 0;
    wsFreshVisibilityCode = wsExpectedVisibilityCode = 0;
    InterlockedExchange(&wsChartLoadIntent, 0);
    InterlockedExchange(&wsChartCancelPending, 0);
    InterlockedExchange(&wsChartFreshCancelPending, 0);
    wsChartGive();
    WorldSettingsDisableMultiplayerVisibility();
    WorldSettingsVisibilityReset();
    WorldSettingsFinishDisasterAttempt(0);
    wsDisasterClearLoaded();
    return WorldSettingsConfigureMultiplayerDisasters(NULL);
}
