"""Desktop session input-method integration, not credentials or plugin paths.

Only desktop UI children inherit these standard selectors/socket address.
The independent profile HOME and model-key allowlists remain unchanged.
"""
DESKTOP_IM_ENV_KEYS=("GTK_IM_MODULE","QT_IM_MODULE","XMODIFIERS","IBUS_ADDRESS")
