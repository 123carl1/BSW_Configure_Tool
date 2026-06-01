/**
 * @file Dem_Host.h
 * @brief Dcm host smoke 使用的 Dem API facade。
 * @version 0.1.0
 * @note 该接口由生成的 Dem_Lcfg 事件表驱动，只验证 Dcm 到 Dem 的调用边界，不替代完整 AUTOSAR Dem。
 */

#ifndef DEM_HOST_H_
#define DEM_HOST_H_

#include "Dem_Lcfg.h"

#define DEM_HOST_RECORD_SNAPSHOT 0x04u
#define DEM_HOST_RECORD_EXTENDED 0x06u
#define DEM_HOST_STATUS_TEST_FAILED DEM_STATUS_TEST_FAILED
#define DEM_HOST_STATUS_PENDING_DTC DEM_STATUS_PENDING_DTC
#define DEM_HOST_STATUS_CONFIRMED_DTC DEM_STATUS_CONFIRMED_DTC
#define DEM_HOST_STATUS_TEST_FAILED_SINCE_LAST_CLEAR DEM_STATUS_TEST_FAILED_SINCE_LAST_CLEAR

void Dem_HostInit(const Dem_ConfigType* configPtr);
void Dem_HostDeInit(void);
Std_ReturnType Dem_HostGetDTCStatusAvailabilityMask(uint8* statusMaskPtr);
Std_ReturnType Dem_HostSetDTCFilter(uint8 statusMask, boolean reportSupportedDtc);
Std_ReturnType Dem_HostGetNextFilteredDTC(uint32* dtcPtr, uint8* statusPtr);
Std_ReturnType Dem_HostGetFirstDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr);
Std_ReturnType Dem_HostGetMostRecentDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr);
Std_ReturnType Dem_HostGetDTCSeverity(uint32 dtc, uint8* severityPtr, uint8* functionalUnitPtr, uint8* statusPtr);
Std_ReturnType Dem_HostClearDTCGroup(uint32 groupOfDtc);
Std_ReturnType Dem_HostSetEventStatus(uint16 eventId, uint8 status, boolean active);
Std_ReturnType Dem_HostReportEventFailed(uint16 eventId);
Std_ReturnType Dem_HostReportEventPassed(uint16 eventId);
Std_ReturnType Dem_HostStartOperationCycle(void);
Std_ReturnType Dem_HostGetEventStatus(uint16 eventId, uint8* statusPtr, boolean* activePtr);
Std_ReturnType Dem_HostEnableDTCSetting(void);
Std_ReturnType Dem_HostDisableDTCSetting(void);
Std_ReturnType Dem_HostSelectDTC(uint32 dtc);
Std_ReturnType Dem_HostGetDTCRecord(
    uint8 recordKind,
    uint8 recordNumber,
    uint32* dtcPtr,
    uint8* statusPtr,
    const uint8** dataPtr,
    uint8* dataLengthPtr);
const Dem_DtcEventType* Dem_HostGetConfiguredEvent(uint16 index);

#endif /* DEM_HOST_H_ */
