use wasmtime::{Config, Engine, Linker, Module, Store};

pub struct WasmPluginSandbox {
    engine: Engine,
    default_fuel_budget: u64,
}

impl WasmPluginSandbox {
    pub fn new(default_fuel_budget: u64) -> Result<Self, String> {
        let mut config = Config::new();
        config.consume_fuel(true);
        let engine = Engine::new(&config).map_err(|e| e.to_string())?;
        Ok(Self {
            engine,
            default_fuel_budget,
        })
    }

    /// Runs a pure WebAssembly plugin function `(i32, i32) -> i32` under a strict fuel cap.
    /// No WASI filesystem or socket capabilities are linked by default.
    pub fn execute_metered_wat(
        &self,
        wat_source: &str,
        arg_a: i32,
        arg_b: i32,
    ) -> Result<i32, String> {
        let module = Module::new(&self.engine, wat_source).map_err(|e| e.to_string())?;
        let mut store = Store::new(&self.engine, ());
        store
            .set_fuel(self.default_fuel_budget)
            .map_err(|e| e.to_string())?;

        let linker = Linker::new(&self.engine);
        let instance = linker
            .instantiate(&mut store, &module)
            .map_err(|e| e.to_string())?;
        let func = instance
            .get_typed_func::<(i32, i32), i32>(&mut store, "run_plugin")
            .map_err(|e| e.to_string())?;

        func.call(&mut store, (arg_a, arg_b))
            .map_err(|e| format!("Wasmtime execution trapped or exhausted fuel: {e}"))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn metered_wat_executes_and_infinite_loop_traps_on_fuel() {
        let sandbox = WasmPluginSandbox::new(500).unwrap();
        let ok_wat = r#"(module (func (export "run_plugin") (param i32 i32) (result i32) local.get 0 local.get 1 i32.add))"#;
        assert_eq!(sandbox.execute_metered_wat(ok_wat, 40, 2).unwrap(), 42);

        let loop_wat = r#"(module (func (export "run_plugin") (param i32 i32) (result i32) (loop $l br $l) i32.const 0))"#;
        let err = sandbox.execute_metered_wat(loop_wat, 0, 0).unwrap_err();
        assert!(err.contains("fuel"));
    }
}
