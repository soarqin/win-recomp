add_win16_port(Ekd2Port src/game.c src/backend.c src/system.c)
set_property(SOURCE "${PC}/runtime/win16/host/mmsystem.c" APPEND PROPERTY
    COMPILE_DEFINITIONS MMSYSTEM_MCISENDCOMMAND=host_mci)
