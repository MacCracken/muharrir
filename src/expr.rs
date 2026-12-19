//! Expression evaluator for property fields.
//!
//! Wraps [`abaco::Evaluator`] so users can type math expressions
//! (e.g. `2*pi`, `sin(45)`, `sqrt(2)/2`) into any numeric editor field.

use abaco::{EvalError, Evaluator, Value};

thread_local! {
    static EVALUATOR: Evaluator = Evaluator::new();
}

/// Longest accepted expression, in bytes.
///
/// abaco's parser recurses once per unary sign or `^`, so unbounded input can
/// overflow the stack and abort the process.
pub const MAX_EXPR_LEN: usize = 1024;

/// abaco functions whose running time grows with the *value* of their argument
/// (or that overflow on large ones). `binomial(1e18, 5e17)` would never finish,
/// freezing the editor from a text field.
const UNBOUNDED_FUNCTIONS: [&str; 4] = ["binomial", "choose", "nextprime", "totient"];

/// Evaluate a math expression string and return the result as `f64`.
///
/// The result is always finite. Returns an error for input longer than
/// [`MAX_EXPR_LEN`], for overflow or undefined results, and for functions with
/// unbounded running time (`binomial`, `choose`, `nextprime`, `totient`).
pub fn eval_f64(expr: &str) -> Result<f64, ExprError> {
    let trimmed = expr.trim();
    if trimmed.is_empty() {
        return Err(ExprError::Empty);
    }
    if trimmed.len() > MAX_EXPR_LEN {
        return Err(ExprError::TooLong(trimmed.len()));
    }
    // The evaluator has no variables, so a name can only be a function call.
    // Calls need a parenthesis, which lets plain arithmetic skip the search.
    if trimmed.contains('(')
        && let Some(name) = UNBOUNDED_FUNCTIONS.iter().find(|f| trimmed.contains(**f))
    {
        return Err(ExprError::Unsupported(name));
    }
    let value = EVALUATOR.with(|ev| ev.eval(trimmed))?;
    let result = match value.as_f64() {
        Some(v) if v.is_finite() => Ok(v),
        Some(v) => Err(ExprError::NotFinite(v)),
        None => Err(ExprError::NotNumeric(value)),
    };
    tracing::trace!(expr = trimmed, ok = result.is_ok(), "expression evaluated");
    result
}

/// Evaluate an expression, falling back to a default value on error.
#[must_use]
#[inline]
pub fn eval_or(expr: &str, default: f64) -> f64 {
    eval_f64(expr).unwrap_or(default)
}

/// Try to evaluate an expression; if it fails, try parsing as a plain number.
///
/// Like [`eval_f64`], never returns NaN or an infinity.
pub fn eval_or_parse(expr: &str) -> Result<f64, ExprError> {
    match eval_f64(expr) {
        Err(e) if !matches!(e, ExprError::TooLong(_)) => expr
            .trim()
            .parse::<f64>()
            .ok()
            .filter(|v| v.is_finite())
            .ok_or_else(|| ExprError::ParseFailed(expr.to_string())),
        result => result,
    }
}

/// Expression evaluation error.
#[derive(Debug, thiserror::Error)]
#[non_exhaustive]
pub enum ExprError {
    /// Input string was empty or whitespace-only.
    #[error("empty expression")]
    Empty,
    /// Input was longer than [`MAX_EXPR_LEN`]; holds its length in bytes.
    #[error("expression too long ({0} bytes, max {MAX_EXPR_LEN})")]
    TooLong(usize),
    /// Expression uses a function with unbounded running time.
    #[error("function not supported in editor fields: {0}")]
    Unsupported(&'static str),
    /// Expression evaluated to NaN or an infinity.
    #[error("result is not a finite number: {0}")]
    NotFinite(f64),
    /// Expression evaluated to a non-numeric value.
    #[error("non-numeric result: {0}")]
    NotNumeric(Value),
    /// Could not evaluate or parse the expression.
    #[error("cannot parse: {0}")]
    ParseFailed(String),
    /// Evaluation error from abaco.
    #[error("eval error: {0}")]
    Eval(#[from] EvalError),
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn eval_arithmetic() {
        assert!((eval_f64("1 + 2 * 3").unwrap() - 7.0).abs() < f64::EPSILON);
    }

    #[test]
    fn eval_constants() {
        assert!((eval_f64("pi").unwrap() - std::f64::consts::PI).abs() < 1e-10);
        assert!((eval_f64("e").unwrap() - std::f64::consts::E).abs() < 1e-10);
        assert!((eval_f64("tau").unwrap() - std::f64::consts::TAU).abs() < 1e-10);
    }

    #[test]
    fn eval_functions() {
        assert!((eval_f64("sqrt(9)").unwrap() - 3.0).abs() < f64::EPSILON);
        assert!(eval_f64("sin(0)").unwrap().abs() < 1e-10);
        assert!((eval_f64("abs(-42)").unwrap() - 42.0).abs() < f64::EPSILON);
    }

    #[test]
    fn eval_plain_number() {
        assert!((eval_f64("42.5").unwrap() - 42.5).abs() < 1e-10);
    }

    #[test]
    fn eval_empty() {
        assert!(matches!(eval_f64(""), Err(ExprError::Empty)));
        assert!(matches!(eval_f64("   "), Err(ExprError::Empty)));
    }

    #[test]
    fn eval_invalid() {
        assert!(eval_f64("+++").is_err());
        assert!(eval_f64("foobar(1)").is_err());
    }

    #[test]
    fn eval_or_fallback() {
        assert!((eval_or("1+1", 0.0) - 2.0).abs() < f64::EPSILON);
        assert!((eval_or("bad", 99.0) - 99.0).abs() < f64::EPSILON);
    }

    #[test]
    fn eval_or_parse_works() {
        assert!((eval_or_parse("2*pi").unwrap() - std::f64::consts::TAU).abs() < 1e-10);
        assert!((eval_or_parse("42.5").unwrap() - 42.5).abs() < f64::EPSILON);
        assert!(eval_or_parse("not_a_number!@#").is_err());
    }

    #[test]
    fn non_finite_results_are_errors() {
        for expr in ["1e308 * 10", "-1e308 * 10", "0^(-1)", "(-8)^0.5", "1e999"] {
            assert!(
                matches!(eval_f64(expr), Err(ExprError::NotFinite(_))),
                "{expr}"
            );
            assert!((eval_or(expr, 7.0) - 7.0).abs() < f64::EPSILON, "{expr}");
        }
        for text in ["NaN", "inf", "-infinity", "1e999"] {
            assert!(eval_or_parse(text).is_err(), "{text}");
        }
    }

    #[test]
    fn length_is_bounded() {
        // Both shapes recurse per character and used to overflow the stack.
        for unit in ["-", "1^"] {
            let long = format!("{}1", unit.repeat(500_000));
            assert!(matches!(eval_f64(&long), Err(ExprError::TooLong(_))));
            assert!(matches!(eval_or_parse(&long), Err(ExprError::TooLong(_))));

            // The longest accepted input must be safe on a small thread stack.
            let longest = format!("{}1", unit.repeat((MAX_EXPR_LEN - 1) / unit.len()));
            std::thread::Builder::new()
                .stack_size(1024 * 1024)
                .spawn(move || eval_f64(&longest).unwrap())
                .unwrap()
                .join()
                .unwrap();
        }
    }

    #[test]
    fn unbounded_functions_are_rejected() {
        for expr in [
            "binomial(1e18, 5e17)",
            "1 + choose(1e18, 5e17)",
            "totient(9223372036854775783)",
            "nextprime(1e20)",
        ] {
            assert!(
                matches!(eval_f64(expr), Err(ExprError::Unsupported(_))),
                "{expr}"
            );
        }
    }

    #[test]
    fn eval_error_exposes_its_source() {
        use std::error::Error;
        let err = eval_f64("1/0").unwrap_err();
        assert!(matches!(err, ExprError::Eval(EvalError::DivisionByZero)));
        assert!(err.source().is_some());
    }
}
