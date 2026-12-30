macro_rules! ajoute {
    ($a:expr, $b:expr) => {
        $a.checked_add($b).expect("trop")
    };
}

macro_rules! fonction {
    ($n:ident) => {
        pub fn $n(v: &[u32]) -> u32 {
            let inutile = 3;
            ajoute!(v[7], 1)
        }
    };
    ($n:ident, $t:ident) => {
        #[derive(Debug, Clone, Default)]
        pub struct $t(pub u32);
        fonction!($n);
    };
}

pub fn avant(x: u32) -> u32 {
    ajoute!(x, 2)
}

fonction!(une);

fonction!(deux, Deux);

macro_rules! statique {
    ($n:ident, $e:expr) => {
        static $n: std::sync::LazyLock<u32> = std::sync::LazyLock::new(|| ajoute!($e, 4));
    };
}

pub fn dedans(v: &[u32]) -> u32 {
    statique!(COMPTE, 5u32);

    macro_rules! k {
        ($e:expr) => {
            $e[9] + *COMPTE
        };
    }
    let f = |x: u32| ajoute!(k!(v), x);
    f(ajoute!(v[0], 1))
}

macro_rules! fabrique {
    ($m:ident, $d:tt) => {
        macro_rules! $m {
            ($d e:expr) => {
                [1u32, 2][$d e]
            };
        }
    };
}

fabrique!(rend, $);

pub async fn attend(i: usize) -> u32 {
    let a = std::future::ready(rend!(i)).await;
    for j in 0..a {
        println!("{} {}", rend!(j as usize), line!());
    }
    let s: Option<u32> = (|| Some(rend!(1) + Some(3u32)?))();
    ajoute!(a, s.unwrap())
}

pub fn lignes() -> (u32, u32, &'static str) {
    macro_rules! ou {
        () => {
            (line!(), column!(), concat!(file!(), stringify!(a b)))
        };
    }
    ou!()
}

thread_local! {
    pub static LOCAL: std::cell::Cell<u32> = const { std::cell::Cell::new(2) };
}

pub fn local() -> u32 {
    LOCAL.with(|x| ajoute!(x.get(), 3))
}

pub mod interne {
    pub fn seule(v: &[u32]) -> u32 {
        ajoute!(v[3], 1)
    }

    fonction!(trois, Trois);
}
