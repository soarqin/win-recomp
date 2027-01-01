#pragma once
#define _CRT_SECURE_NO_WARNINGS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "native32.h"

#define IMAGE_BASE 0x400000u
#define REDIRECT(name) native32_redirect(#name, local_##name)
extern int testing;
int storage_init(void);
void replay_setup(void);
