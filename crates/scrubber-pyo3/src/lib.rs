use policy_core::{IntegrityLevel, MemoryAdmissionGate, TextScrubber82};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::collections::HashSet;

#[pyclass(frozen)]
#[derive(Default)]
pub struct PyScrubber {
    inner: TextScrubber82,
}

#[pymethods]
impl PyScrubber {
    #[new]
    pub fn new() -> Self {
        Self::default()
    }

    /// Runs the 82-rule 4-pass scrubber while detaching from the Python runtime
    /// so free-threaded Python 3.14t worker threads never block.
    pub fn scrub(
        &self,
        py: Python<'_>,
        text: String,
        valid_receipts: Vec<String>,
        platform: String,
    ) -> PyResult<String> {
        let receipt_set: HashSet<String> = valid_receipts.into_iter().collect();
        let report = py.detach(|| {
            self.inner
                .scrub_four_pass(&text, &receipt_set, &platform)
        });
        serde_json::to_string(&report)
            .map_err(|e| PyValueError::new_err(format!("Serialization error: {e}")))
    }
}

#[pyfunction]
pub fn check_memory_admission(
    target_table: &str,
    is_trusted: bool,
    content: &str,
    existing_entries: Vec<String>,
) -> PyResult<bool> {
    let integrity = if is_trusted {
        IntegrityLevel::Trusted
    } else {
        IntegrityLevel::Untrusted
    };
    match MemoryAdmissionGate::validate_write(target_table, integrity, content, &existing_entries) {
        Ok(()) => Ok(true),
        Err(e) => Err(PyValueError::new_err(e.to_string())),
    }
}

#[pymodule(gil_used = false)]
fn nexus_scrubber(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PyScrubber>()?;
    m.add_function(wrap_pyfunction!(check_memory_admission, m)?)?;
    Ok(())
}
