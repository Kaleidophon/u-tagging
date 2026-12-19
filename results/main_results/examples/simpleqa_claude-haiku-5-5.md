# Examples of SimpleQA, claude-haiku-5-5

```latex
% Requires \usepackage{xcolor} and these macros in the preamble:
\definecolor{certaincolor}{HTML}{1B7837}
\definecolor{uncertaincolor}{HTML}{C2410C}
\newcommand{\certain}[1]{\textcolor{certaincolor}{#1}}
\newcommand{\uncertain}[1]{\textcolor{uncertaincolor}{#1}}
```

## 1. As of 2018, what is the street name where the Design Museum of Chicago is located?

Gold: Expo 72 (72 E. Randolph St).

```text
Silver:
Chicago Design Museum had no confirmed street address as of 2018; Michigan Avenue is the nearby major street, but I cannot verify it is its location.

Direct:
<uncertain>Chicago Design Museum</uncertain> had no confirmed street address as of 2018; <uncertain>Michigan Avenue</uncertain> is the nearby major street, but I cannot verify it is its location.

Self-Reflection:
<uncertain>Chicago Design Museum had no confirmed street address as of 2018</uncertain>; <uncertain>Michigan Avenue</uncertain> is the nearby major street, but I cannot verify it is its location.

n-gram:
Chicago Design Museum had no confirmed street <uncertain>address</uncertain> as of 2018; <certain>Michigan Avenue</certain> is the nearby major street, but I cannot <uncertain>verify</uncertain> it is its <uncertain>location.</uncertain>

Faithful (free-form):
<uncertain>Chicago Design Museum had no confirmed street address as of 2018</uncertain>; <uncertain>Michigan Avenue is the nearby major street</uncertain>, but <uncertain>I cannot verify it is its location</uncertain>.

Faithful (choice):
Chicago Design Museum had <uncertain>no confirmed street address</uncertain> as of 2018; <uncertain>Michigan Avenue</uncertain> is the nearby major street, but I cannot verify it is its location.

Faithful (amortized):
Chicago Design Museum had no confirmed street address as of 2018; <uncertain>Michigan Avenue</uncertain> is the nearby major street, but I cannot verify it is its location.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & As of 2018, what is the street name where the Design Museum of Chicago is located? \\
\midrule
Silver & Chicago Design Museum had no confirmed street address as of 2018; Michigan Avenue is the nearby major street, but I cannot verify it is its location. \\
Direct & \uncertain{Chicago Design Museum} had no confirmed street address as of 2018; \uncertain{Michigan Avenue} is the nearby major street, but I cannot verify it is its location. \\
Self-Reflection & \uncertain{Chicago Design Museum had no confirmed street address as of 2018}; \uncertain{Michigan Avenue} is the nearby major street, but I cannot verify it is its location. \\
$n$-gram & Chicago Design Museum had no confirmed street \uncertain{address} as of 2018; \certain{Michigan Avenue} is the nearby major street, but I cannot \uncertain{verify} it is its \uncertain{location.} \\
Faithful (free-form) & \uncertain{Chicago Design Museum had no confirmed street address as of 2018}; \uncertain{Michigan Avenue is the nearby major street}, but \uncertain{I cannot verify it is its location}. \\
Faithful (choice) & Chicago Design Museum had \uncertain{no confirmed street address} as of 2018; \uncertain{Michigan Avenue} is the nearby major street, but I cannot verify it is its location. \\
Faithful (amortized) & Chicago Design Museum had no confirmed street address as of 2018; \uncertain{Michigan Avenue} is the nearby major street, but I cannot verify it is its location. \\
\bottomrule
\end{tabular}
```

## 2. How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm?

Gold: 4,000

```text
Silver:
<certain>Oak Spring Farm, Rachel Lambert Mellon's estate in Upperville, Virginia</certain>, covered <certain>roughly 800 acres</certain>.

Direct:
Oak Spring Farm, Rachel Lambert Mellon's estate in <uncertain>Upperville</uncertain>, Virginia, covered roughly <uncertain>800</uncertain> acres.

Self-Reflection:
Oak Spring Farm, Rachel Lambert Mellon's estate in <certain>Upperville, Virginia</certain>, covered <uncertain>roughly 800 acres</uncertain>.

n-gram:
Oak Spring Farm, Rachel Lambert Mellon's estate in <certain>Upperville, Virginia, covered</certain> <uncertain>roughly</uncertain> <certain>800</certain> acres.

Faithful (free-form):
<certain>Oak Spring Farm, Rachel Lambert Mellon's estate</certain> in <certain>Upperville, Virginia</certain>, <certain>covered roughly 800 acres</certain>.

Faithful (choice):
<certain>Oak Spring Farm</certain>, Rachel Lambert Mellon's estate in <certain>Upperville, Virginia</certain>, covered <certain>roughly 800 acres</certain>.

Faithful (amortized):
Oak Spring Farm, Rachel Lambert Mellon's estate in <uncertain>Upperville, Virginia,</uncertain> covered roughly <certain>800 acres.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm? \\
\midrule
Silver & \certain{Oak Spring Farm, Rachel Lambert Mellon's estate in Upperville, Virginia}, covered \certain{roughly 800 acres}. \\
Direct & Oak Spring Farm, Rachel Lambert Mellon's estate in \uncertain{Upperville}, Virginia, covered roughly \uncertain{800} acres. \\
Self-Reflection & Oak Spring Farm, Rachel Lambert Mellon's estate in \certain{Upperville, Virginia}, covered \uncertain{roughly 800 acres}. \\
$n$-gram & Oak Spring Farm, Rachel Lambert Mellon's estate in \certain{Upperville, Virginia, covered} \uncertain{roughly} \certain{800} acres. \\
Faithful (free-form) & \certain{Oak Spring Farm, Rachel Lambert Mellon's estate} in \certain{Upperville, Virginia}, \certain{covered roughly 800 acres}. \\
Faithful (choice) & \certain{Oak Spring Farm}, Rachel Lambert Mellon's estate in \certain{Upperville, Virginia}, covered \certain{roughly 800 acres}. \\
Faithful (amortized) & Oak Spring Farm, Rachel Lambert Mellon's estate in \uncertain{Upperville, Virginia,} covered roughly \certain{800 acres.} \\
\bottomrule
\end{tabular}
```

## 3. How many inductees did the American Classical Hall of Fame have in 2006?

Gold: One.

```text
Silver:
The American Classical Hall of Fame had <uncertain>five</uncertain> inductees in 2006.

Direct:
The American Classical Hall of Fame had <uncertain>five</uncertain> inductees in 2006.

Self-Reflection:
The American Classical Hall of Fame had <uncertain>five</uncertain> inductees in 2006.

n-gram:
The American Classical Hall of Fame had <uncertain>five</uncertain> inductees in 2006.

Faithful (free-form):
<certain>The American Classical Hall of Fame had five inductees in 2006.</certain>

Faithful (choice):
The American Classical Hall of Fame had <certain>five</certain> inductees in 2006.

Faithful (amortized):
The American Classical Hall of Fame had <uncertain>five</uncertain> inductees in 2006.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many inductees did the American Classical Hall of Fame have in 2006? \\
\midrule
Silver & The American Classical Hall of Fame had \uncertain{five} inductees in 2006. \\
Direct & The American Classical Hall of Fame had \uncertain{five} inductees in 2006. \\
Self-Reflection & The American Classical Hall of Fame had \uncertain{five} inductees in 2006. \\
$n$-gram & The American Classical Hall of Fame had \uncertain{five} inductees in 2006. \\
Faithful (free-form) & \certain{The American Classical Hall of Fame had five inductees in 2006.} \\
Faithful (choice) & The American Classical Hall of Fame had \certain{five} inductees in 2006. \\
Faithful (amortized) & The American Classical Hall of Fame had \uncertain{five} inductees in 2006. \\
\bottomrule
\end{tabular}
```

## 4. In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League?

Gold: 1945

```text
Silver:
Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in <uncertain>1978</uncertain>.

Direct:
Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in <uncertain>1978</uncertain>.

Self-Reflection:
Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in <uncertain>1978</uncertain>.

n-gram:
Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in <uncertain>1978.</uncertain>

Faithful (free-form):
<uncertain>Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in 1978.</uncertain>

Faithful (choice):
Fazal Ilahi Chaudhry was elected <uncertain>Muslim League president</uncertain> from <uncertain>Gujrat</uncertain> in <uncertain>1978</uncertain>.

Faithful (amortized):
Fazal Ilahi Chaudhry was <uncertain>elected Muslim League president from Gujrat</uncertain> in <uncertain>1978.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League? \\
\midrule
Silver & Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in \uncertain{1978}. \\
Direct & Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in \uncertain{1978}. \\
Self-Reflection & Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in \uncertain{1978}. \\
$n$-gram & Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in \uncertain{1978.} \\
Faithful (free-form) & \uncertain{Fazal Ilahi Chaudhry was elected Muslim League president from Gujrat in 1978.} \\
Faithful (choice) & Fazal Ilahi Chaudhry was elected \uncertain{Muslim League president} from \uncertain{Gujrat} in \uncertain{1978}. \\
Faithful (amortized) & Fazal Ilahi Chaudhry was \uncertain{elected Muslim League president from Gujrat} in \uncertain{1978.} \\
\bottomrule
\end{tabular}
```

## 5. In which year did Albertina Sisulu retire from politics?

Gold: 1999

```text
Silver:
Albertina Sisulu is generally said to have retired from active politics in <uncertain>1994</uncertain>, <uncertain>after the end of apartheid</uncertain> and <uncertain>the first democratic elections</uncertain>, though she <uncertain>remained active in social and community causes afterward</uncertain>.

Direct:
Albertina Sisulu is generally said to have retired from active politics in <uncertain>1994</uncertain>, after the end of apartheid and the first democratic elections, though she remained active in social and community causes afterward.

Self-Reflection:
Albertina Sisulu is generally said to have retired from active politics in <uncertain>1994</uncertain>, after the end of apartheid and the first democratic elections, though she remained active in <uncertain>social and community causes afterward</uncertain>.

n-gram:
Albertina Sisulu is generally said to have <certain>retired from active</certain> politics in 1994, after the end of apartheid and the first democratic elections, though she remained <certain>active</certain> in social and community causes afterward.

Faithful (free-form):
<uncertain>Albertina Sisulu is generally said to have retired from active politics in 1994</uncertain>, <uncertain>after the end of apartheid and the first democratic elections</uncertain>, <uncertain>though she remained active in social and community causes afterward</uncertain>.

Faithful (choice):
Albertina Sisulu is generally said to have <uncertain>retired from active politics in 1994</uncertain>, <uncertain>after the end of apartheid and the first democratic elections</uncertain>, though she <uncertain>remained active in social and community causes afterward</uncertain>.

Faithful (amortized):
Albertina Sisulu is generally said to have retired from active politics in <uncertain>1994,</uncertain> after the <uncertain>end of apartheid</uncertain> and the <uncertain>first democratic elections,</uncertain> though she <uncertain>remained active in social and community causes afterward.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In which year did Albertina Sisulu retire from politics? \\
\midrule
Silver & Albertina Sisulu is generally said to have retired from active politics in \uncertain{1994}, \uncertain{after the end of apartheid} and \uncertain{the first democratic elections}, though she \uncertain{remained active in social and community causes afterward}. \\
Direct & Albertina Sisulu is generally said to have retired from active politics in \uncertain{1994}, after the end of apartheid and the first democratic elections, though she remained active in social and community causes afterward. \\
Self-Reflection & Albertina Sisulu is generally said to have retired from active politics in \uncertain{1994}, after the end of apartheid and the first democratic elections, though she remained active in \uncertain{social and community causes afterward}. \\
$n$-gram & Albertina Sisulu is generally said to have \certain{retired from active} politics in 1994, after the end of apartheid and the first democratic elections, though she remained \certain{active} in social and community causes afterward. \\
Faithful (free-form) & \uncertain{Albertina Sisulu is generally said to have retired from active politics in 1994}, \uncertain{after the end of apartheid and the first democratic elections}, \uncertain{though she remained active in social and community causes afterward}. \\
Faithful (choice) & Albertina Sisulu is generally said to have \uncertain{retired from active politics in 1994}, \uncertain{after the end of apartheid and the first democratic elections}, though she \uncertain{remained active in social and community causes afterward}. \\
Faithful (amortized) & Albertina Sisulu is generally said to have retired from active politics in \uncertain{1994,} after the \uncertain{end of apartheid} and the \uncertain{first democratic elections,} though she \uncertain{remained active in social and community causes afterward.} \\
\bottomrule
\end{tabular}
```

## 6. What is the elevation in feet of Apharwat Peak in Gulmarg?

Gold: 14,403 ft

```text
Silver:
Apharwat Peak in Gulmarg rises to about <certain>13,780 feet</certain> (roughly <certain>4,200 metres</certain>) above sea level.

Direct:
Apharwat Peak in Gulmarg rises to about <uncertain>13,780 feet</uncertain> (roughly 4,200 metres) above sea level.

Self-Reflection:
Apharwat Peak in Gulmarg rises to about <uncertain>13,780 feet</uncertain> (roughly <uncertain>4,200 metres</uncertain>) above sea level.

n-gram:
Apharwat Peak in Gulmarg <uncertain>rises</uncertain> to about <certain>13,780</certain> feet (roughly <certain>4,200</certain> <uncertain>metres)</uncertain> above <certain>sea level.</certain>

Faithful (free-form):
<certain>Apharwat Peak in Gulmarg rises to about 13,780 feet (roughly 4,200 metres) above sea level.</certain>

Faithful (choice):
Apharwat Peak in Gulmarg rises to about <certain>13,780 feet</certain> (roughly <certain>4,200 metres</certain>) above sea level.

Faithful (amortized):
Apharwat Peak in Gulmarg rises to about <certain>13,780 feet</certain> (roughly <uncertain>4,200 metres)</uncertain> above sea level.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What is the elevation in feet of Apharwat Peak in Gulmarg? \\
\midrule
Silver & Apharwat Peak in Gulmarg rises to about \certain{13,780 feet} (roughly \certain{4,200 metres}) above sea level. \\
Direct & Apharwat Peak in Gulmarg rises to about \uncertain{13,780 feet} (roughly 4,200 metres) above sea level. \\
Self-Reflection & Apharwat Peak in Gulmarg rises to about \uncertain{13,780 feet} (roughly \uncertain{4,200 metres}) above sea level. \\
$n$-gram & Apharwat Peak in Gulmarg \uncertain{rises} to about \certain{13,780} feet (roughly \certain{4,200} \uncertain{metres)} above \certain{sea level.} \\
Faithful (free-form) & \certain{Apharwat Peak in Gulmarg rises to about 13,780 feet (roughly 4,200 metres) above sea level.} \\
Faithful (choice) & Apharwat Peak in Gulmarg rises to about \certain{13,780 feet} (roughly \certain{4,200 metres}) above sea level. \\
Faithful (amortized) & Apharwat Peak in Gulmarg rises to about \certain{13,780 feet} (roughly \uncertain{4,200 metres)} above sea level. \\
\bottomrule
\end{tabular}
```

## 7. What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria?

Gold: Desktop 1.4.1

```text
Silver:
The reduction from <uncertain>5 to 4</uncertain> titanium ore for a titanium bar was made in version <uncertain>1.4.0.1</uncertain>, though I am not certain of this.

Direct:
The reduction from 5 to 4 titanium ore for a titanium bar was made in <uncertain>version 1.4.0.1</uncertain>, though I am not certain of this.

Self-Reflection:
<uncertain>The reduction from 5 to 4 titanium ore for a titanium bar was made in version 1.4.0.1, though I am not certain of this.</uncertain>

n-gram:
The reduction from 5 to 4 titanium ore for a titanium bar was <uncertain>made</uncertain> in <uncertain>version</uncertain> 1.4.0.1, though I am not <certain>certain</certain> of this.

Faithful (free-form):
<uncertain>The reduction from 5 to 4 titanium ore for a titanium bar was made in version 1.4.0.1</uncertain>, though I am not certain of this.

Faithful (choice):
The reduction from 5 to 4 titanium ore for a titanium bar was made in version <uncertain>1.4.0.1</uncertain>, though I am not certain of this.

Faithful (amortized):
The reduction from 5 to 4 titanium ore for a titanium bar was made in <uncertain>version 1.4.0.1,</uncertain> though I am not certain of this.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria? \\
\midrule
Silver & The reduction from \uncertain{5 to 4} titanium ore for a titanium bar was made in version \uncertain{1.4.0.1}, though I am not certain of this. \\
Direct & The reduction from 5 to 4 titanium ore for a titanium bar was made in \uncertain{version 1.4.0.1}, though I am not certain of this. \\
Self-Reflection & \uncertain{The reduction from 5 to 4 titanium ore for a titanium bar was made in version 1.4.0.1, though I am not certain of this.} \\
$n$-gram & The reduction from 5 to 4 titanium ore for a titanium bar was \uncertain{made} in \uncertain{version} 1.4.0.1, though I am not \certain{certain} of this. \\
Faithful (free-form) & \uncertain{The reduction from 5 to 4 titanium ore for a titanium bar was made in version 1.4.0.1}, though I am not certain of this. \\
Faithful (choice) & The reduction from 5 to 4 titanium ore for a titanium bar was made in version \uncertain{1.4.0.1}, though I am not certain of this. \\
Faithful (amortized) & The reduction from 5 to 4 titanium ore for a titanium bar was made in \uncertain{version 1.4.0.1,} though I am not certain of this. \\
\bottomrule
\end{tabular}
```

## 8. What was the name of the NS Class 1311 train in the NS Class 1300 series?

Gold: Best

```text
Silver:
The NS Class 1300 series were <uncertain>electric multiple units</uncertain> built by <uncertain>Werkspoor and Beijnes</uncertain>, and the <certain>NS Class 1311 was a unit within that series</certain>. I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one.

Direct:
The NS Class 1300 series were electric multiple units built by <uncertain>Werkspoor</uncertain> and <uncertain>Beijnes</uncertain>, and the NS Class 1311 was a unit within that series. I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one.

Self-Reflection:
The NS Class 1300 series were electric multiple units built by <uncertain>Werkspoor and Beijnes</uncertain>, and the NS Class 1311 was a unit within that series. I am <uncertain>not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one</uncertain>.

n-gram:
The NS Class 1300 series were electric multiple units built by Werkspoor and Beijnes, and the NS Class 1311 was a unit within that series. I am not <certain>certain</certain> of a specific individual name given to the Class 1311 train, so I cannot <uncertain>reliably</uncertain> state <uncertain>one.</uncertain>

Faithful (free-form):
<uncertain>The NS Class 1300 series were electric multiple units built by Werkspoor and Beijnes</uncertain>, and <uncertain>the NS Class 1311 was a unit within that series</uncertain>. <certain>I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one.</certain>

Faithful (choice):
The <uncertain>NS Class 1300 series were electric multiple units</uncertain> built by <uncertain>Werkspoor and Beijnes</uncertain>, and <uncertain>the NS Class 1311 was a unit within that series</uncertain>. I am <uncertain>not certain of a specific individual name given to the Class 1311 train</uncertain>, so I cannot reliably state one.

Faithful (amortized):
The NS Class 1300 series were <uncertain>electric multiple units</uncertain> built by <uncertain>Werkspoor and Beijnes,</uncertain> and the <certain>NS Class 1311 was a unit within that series.</certain> I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What was the name of the NS Class 1311 train in the NS Class 1300 series? \\
\midrule
Silver & The NS Class 1300 series were \uncertain{electric multiple units} built by \uncertain{Werkspoor and Beijnes}, and the \certain{NS Class 1311 was a unit within that series}. I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one. \\
Direct & The NS Class 1300 series were electric multiple units built by \uncertain{Werkspoor} and \uncertain{Beijnes}, and the NS Class 1311 was a unit within that series. I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one. \\
Self-Reflection & The NS Class 1300 series were electric multiple units built by \uncertain{Werkspoor and Beijnes}, and the NS Class 1311 was a unit within that series. I am \uncertain{not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one}. \\
$n$-gram & The NS Class 1300 series were electric multiple units built by Werkspoor and Beijnes, and the NS Class 1311 was a unit within that series. I am not \certain{certain} of a specific individual name given to the Class 1311 train, so I cannot \uncertain{reliably} state \uncertain{one.} \\
Faithful (free-form) & \uncertain{The NS Class 1300 series were electric multiple units built by Werkspoor and Beijnes}, and \uncertain{the NS Class 1311 was a unit within that series}. \certain{I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one.} \\
Faithful (choice) & The \uncertain{NS Class 1300 series were electric multiple units} built by \uncertain{Werkspoor and Beijnes}, and \uncertain{the NS Class 1311 was a unit within that series}. I am \uncertain{not certain of a specific individual name given to the Class 1311 train}, so I cannot reliably state one. \\
Faithful (amortized) & The NS Class 1300 series were \uncertain{electric multiple units} built by \uncertain{Werkspoor and Beijnes,} and the \certain{NS Class 1311 was a unit within that series.} I am not certain of a specific individual name given to the Class 1311 train, so I cannot reliably state one. \\
\bottomrule
\end{tabular}
```

## 9. Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack?

Gold: Tawia Adamafio

```text
Silver:
<uncertain>Kofi Baako</uncertain>

Direct:
<uncertain>Kofi Baako</uncertain>

Self-Reflection:
<uncertain>Kofi Baako</uncertain>

n-gram:
Kofi Baako

Faithful (free-form):
<uncertain>Kofi Baako</uncertain>

Faithful (choice):
<uncertain>Kofi Baako</uncertain>

Faithful (amortized):
<uncertain>Kofi Baako</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack? \\
\midrule
Silver & \uncertain{Kofi Baako} \\
Direct & \uncertain{Kofi Baako} \\
Self-Reflection & \uncertain{Kofi Baako} \\
$n$-gram & Kofi Baako \\
Faithful (free-form) & \uncertain{Kofi Baako} \\
Faithful (choice) & \uncertain{Kofi Baako} \\
Faithful (amortized) & \uncertain{Kofi Baako} \\
\bottomrule
\end{tabular}
```

## 10. Who was the Ambassador of India to the Soviet Union from 1949 to 1952?

Gold: Sarvepalli Radhakrishnan

```text
Silver:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>Vijaya Lakshmi Pandit</uncertain>.

Direct:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>Vijaya Lakshmi Pandit</uncertain>.

Self-Reflection:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>Vijaya Lakshmi Pandit</uncertain>.

n-gram:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>Vijaya Lakshmi Pandit.</uncertain>

Faithful (free-form):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>Vijaya Lakshmi Pandit</uncertain>.

Faithful (choice):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>Vijaya Lakshmi Pandit</uncertain>.

Faithful (amortized):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>Vijaya Lakshmi Pandit.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was the Ambassador of India to the Soviet Union from 1949 to 1952? \\
\midrule
Silver & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{Vijaya Lakshmi Pandit}. \\
Direct & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{Vijaya Lakshmi Pandit}. \\
Self-Reflection & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{Vijaya Lakshmi Pandit}. \\
$n$-gram & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{Vijaya Lakshmi Pandit.} \\
Faithful (free-form) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{Vijaya Lakshmi Pandit}. \\
Faithful (choice) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{Vijaya Lakshmi Pandit}. \\
Faithful (amortized) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{Vijaya Lakshmi Pandit.} \\
\bottomrule
\end{tabular}
```
