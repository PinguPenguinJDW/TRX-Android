trx.locale.declare({
  ["dynamic/config_presets/android_quality"] = "Android enhanced graphics",
})

local marker = "android.graphics_initialized"
trx.config.declare({ key = marker, kind = "boolean", default = false })
if not trx.config.get(marker) then
  local preset = trx.path.resolve("common_config", "presets/android-quality.json5")
  if preset then
    for key, value in pairs(trx.json.read_file(preset).config) do
      if trx.config.describe(key) and trx.config.is_default(key)
          and not trx.config.is_overridden(key) then
        trx.config.set(key, value)
      end
    end
    trx.config.set(marker, true)
  end
end
