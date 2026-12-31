#include "shim.h"

/* AVIFile is unavailable. Preserve the Win16 stack and report AVIERR_UNSUPPORTED. */
void AVIFILE_AVIFILEINIT(CPU *cpu) { cpu->sp += 4; }
void AVIFILE_AVIFILEEXIT(CPU *cpu) { cpu->sp += 4; }
void AVIFILE_AVIFILEOPEN(CPU *cpu) { finish(cpu, 14, 0x80044065); }
void AVIFILE_AVIFILERELEASE(CPU *cpu) { finish(cpu, 4, 0); }
void AVIFILE_AVIFILEGETSTREAM(CPU *cpu) { finish(cpu, 16, 0x80044065); }
void AVIFILE_AVISTREAMOPENFROMFILE(CPU *cpu) { finish(cpu, 22, 0x80044065); }
void AVIFILE_AVISTREAMRELEASE(CPU *cpu) { finish(cpu, 4, 0); }
void AVIFILE_AVISTREAMINFO(CPU *cpu) { finish(cpu, 12, 0x80044065); }
void AVIFILE_AVISTREAMREADFORMAT(CPU *cpu) { finish(cpu, 16, 0x80044065); }
void AVIFILE_AVISTREAMREAD(CPU *cpu) { finish(cpu, 28, 0x80044065); }
void AVIFILE_AVISTREAMLENGTH(CPU *cpu) { finish(cpu, 4, -1); }
void AVIFILE_AVISTREAMSTART(CPU *cpu) { finish(cpu, 4, -1); }
void AVIFILE_AVISTREAMFINDSAMPLE(CPU *cpu) { finish(cpu, 12, -1); }
void AVIFILE_AVISTREAMTIMETOSAMPLE(CPU *cpu) { finish(cpu, 8, -1); }
void AVIFILE_AVISTREAMSAMPLETOTIME(CPU *cpu) { finish(cpu, 8, -1); }
void MSVIDEO_ICLOCATE(CPU *cpu) { finish(cpu, 18, 0); }
void MSVIDEO_ICCLOSE(CPU *cpu) { finish(cpu, 2, 0); }
void MSVIDEO_ICSENDMESSAGE(CPU *cpu) { finish(cpu, 12, -1); }
void MSVIDEO__ICMESSAGE(CPU *cpu) { finish(cpu, 0, -1); }
