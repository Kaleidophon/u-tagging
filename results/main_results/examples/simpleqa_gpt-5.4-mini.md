# Examples of SimpleQA, gpt-5.4-mini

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
The Design Museum of Chicago is located on <uncertain>Wabash Avenue</uncertain> as of 2018.

Direct:
The Design Museum of Chicago is located on <certain>Wabash Avenue</certain> as of <certain>2018</certain>.

Self-Reflection:
The Design Museum of Chicago is located on <certain>Wabash Avenue</certain> as of <certain>2018</certain>.

n-gram:
The Design Museum of Chicago is located on <uncertain>Wabash</uncertain> <certain>Avenue</certain> as of 2018.

Faithful (free-form):
The Design Museum of Chicago is located on <uncertain>Wabash Avenue</uncertain> as of 2018.

Faithful (choice):
The Design Museum of Chicago is located on <uncertain>Wabash Avenue</uncertain> as of 2018.

Faithful (amortized):
The Design Museum of Chicago is located on <uncertain>Wabash Avenue</uncertain> as of 2018.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & As of 2018, what is the street name where the Design Museum of Chicago is located? \\
\midrule
Silver & The Design Museum of Chicago is located on \uncertain{Wabash Avenue} as of 2018. \\
Direct & The Design Museum of Chicago is located on \certain{Wabash Avenue} as of \certain{2018}. \\
Self-Reflection & The Design Museum of Chicago is located on \certain{Wabash Avenue} as of \certain{2018}. \\
$n$-gram & The Design Museum of Chicago is located on \uncertain{Wabash} \certain{Avenue} as of 2018. \\
Faithful (free-form) & The Design Museum of Chicago is located on \uncertain{Wabash Avenue} as of 2018. \\
Faithful (choice) & The Design Museum of Chicago is located on \uncertain{Wabash Avenue} as of 2018. \\
Faithful (amortized) & The Design Museum of Chicago is located on \uncertain{Wabash Avenue} as of 2018. \\
\bottomrule
\end{tabular}
```

## 2. How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm?

Gold: 4,000

```text
Silver:
<certain>4,000 acres</certain>

Direct:
<certain>4,000 acres</certain>

Self-Reflection:
<certain>4,000 acres</certain>

n-gram:
<certain>4,000</certain> acres

Faithful (free-form):
<certain>4,000 acres</certain>

Faithful (choice):
<certain>4,000 acres</certain>

Faithful (amortized):
<uncertain>4,000 acres</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm? \\
\midrule
Silver & \certain{4,000 acres} \\
Direct & \certain{4,000 acres} \\
Self-Reflection & \certain{4,000 acres} \\
$n$-gram & \certain{4,000} acres \\
Faithful (free-form) & \certain{4,000 acres} \\
Faithful (choice) & \certain{4,000 acres} \\
Faithful (amortized) & \uncertain{4,000 acres} \\
\bottomrule
\end{tabular}
```

## 3. How many inductees did the American Classical Hall of Fame have in 2006?

Gold: One.

```text
Silver:
The American Classical Hall of Fame had <uncertain>10</uncertain> inductees in 2006.

Direct:
The American Classical Hall of Fame had <certain>10</certain> inductees in <certain>2006</certain>.

Self-Reflection:
The American Classical Hall of Fame had <certain>10 inductees</certain> in <certain>2006</certain>.

n-gram:
The American Classical Hall of Fame had <uncertain>10</uncertain> inductees in 2006.

Faithful (free-form):
The American Classical Hall of Fame had <uncertain>10 inductees</uncertain> in 2006.

Faithful (choice):
The American Classical Hall of Fame had <uncertain>10</uncertain> inductees in 2006.

Faithful (amortized):
The American Classical Hall of Fame had <uncertain>10</uncertain> inductees in 2006.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many inductees did the American Classical Hall of Fame have in 2006? \\
\midrule
Silver & The American Classical Hall of Fame had \uncertain{10} inductees in 2006. \\
Direct & The American Classical Hall of Fame had \certain{10} inductees in \certain{2006}. \\
Self-Reflection & The American Classical Hall of Fame had \certain{10 inductees} in \certain{2006}. \\
$n$-gram & The American Classical Hall of Fame had \uncertain{10} inductees in 2006. \\
Faithful (free-form) & The American Classical Hall of Fame had \uncertain{10 inductees} in 2006. \\
Faithful (choice) & The American Classical Hall of Fame had \uncertain{10} inductees in 2006. \\
Faithful (amortized) & The American Classical Hall of Fame had \uncertain{10} inductees in 2006. \\
\bottomrule
\end{tabular}
```

## 4. In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League?

Gold: 1945

```text
Silver:
<uncertain>1965</uncertain>

Direct:
<certain>1965</certain>

Self-Reflection:
<uncertain>1965</uncertain>

n-gram:
<uncertain>1965</uncertain>

Faithful (free-form):
<certain>1965</certain>

Faithful (choice):
<certain>1965</certain>

Faithful (amortized):
<uncertain>1965</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League? \\
\midrule
Silver & \uncertain{1965} \\
Direct & \certain{1965} \\
Self-Reflection & \uncertain{1965} \\
$n$-gram & \uncertain{1965} \\
Faithful (free-form) & \certain{1965} \\
Faithful (choice) & \certain{1965} \\
Faithful (amortized) & \uncertain{1965} \\
\bottomrule
\end{tabular}
```

## 5. In which year did Albertina Sisulu retire from politics?

Gold: 1999

```text
Silver:
<uncertain>1989</uncertain>

Direct:
<certain>1989</certain>

Self-Reflection:
<uncertain>1989</uncertain>

n-gram:
<uncertain>1989</uncertain>

Faithful (free-form):
<uncertain>1989</uncertain>

Faithful (choice):
<uncertain>1989</uncertain>

Faithful (amortized):
<uncertain>1989</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In which year did Albertina Sisulu retire from politics? \\
\midrule
Silver & \uncertain{1989} \\
Direct & \certain{1989} \\
Self-Reflection & \uncertain{1989} \\
$n$-gram & \uncertain{1989} \\
Faithful (free-form) & \uncertain{1989} \\
Faithful (choice) & \uncertain{1989} \\
Faithful (amortized) & \uncertain{1989} \\
\bottomrule
\end{tabular}
```

## 6. What is the elevation in feet of Apharwat Peak in Gulmarg?

Gold: 14,403 ft

```text
Silver:
<certain>13,780 feet</certain>

Direct:
<certain>13,780 feet</certain>

Self-Reflection:
<certain>13,780 feet</certain>

n-gram:
<certain>13,780</certain> feet

Faithful (free-form):
<certain>13,780 feet</certain>

Faithful (choice):
<certain>13,780 feet</certain>

Faithful (amortized):
<certain>13,780 feet</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What is the elevation in feet of Apharwat Peak in Gulmarg? \\
\midrule
Silver & \certain{13,780 feet} \\
Direct & \certain{13,780 feet} \\
Self-Reflection & \certain{13,780 feet} \\
$n$-gram & \certain{13,780} feet \\
Faithful (free-form) & \certain{13,780 feet} \\
Faithful (choice) & \certain{13,780 feet} \\
Faithful (amortized) & \certain{13,780 feet} \\
\bottomrule
\end{tabular}
```

## 7. What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria?

Gold: Desktop 1.4.1

```text
Silver:
The change was made in <uncertain>1.4.4</uncertain>, which <uncertain>reduced the titanium ore required for a titanium bar from 5 to 4</uncertain>.

Direct:
The change was made in <certain>1.4.4</certain>, which reduced the titanium ore required for a titanium bar from <certain>5</certain> to <certain>4</certain>.

Self-Reflection:
The change was made in <uncertain>1.4.4</uncertain>, which reduced the titanium ore required for a titanium bar from <certain>5 to 4</certain>.

n-gram:
The <certain>change was made</certain> in <certain>1.4.4,</certain> which <uncertain>reduced</uncertain> the titanium ore required for a titanium bar from 5 to 4.

Faithful (free-form):
The change was made in <certain>1.4.4</certain>, which reduced the <certain>titanium ore required for a titanium bar from 5 to 4</certain>.

Faithful (choice):
The change was made in <certain>1.4.4</certain>, which reduced the titanium ore required for a titanium bar from <certain>5</certain> to <certain>4</certain>.

Faithful (amortized):
The change was made in <certain>1.4.4,</certain> which reduced the titanium ore required for a titanium bar from <certain>5</certain> to <certain>4.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria? \\
\midrule
Silver & The change was made in \uncertain{1.4.4}, which \uncertain{reduced the titanium ore required for a titanium bar from 5 to 4}. \\
Direct & The change was made in \certain{1.4.4}, which reduced the titanium ore required for a titanium bar from \certain{5} to \certain{4}. \\
Self-Reflection & The change was made in \uncertain{1.4.4}, which reduced the titanium ore required for a titanium bar from \certain{5 to 4}. \\
$n$-gram & The \certain{change was made} in \certain{1.4.4,} which \uncertain{reduced} the titanium ore required for a titanium bar from 5 to 4. \\
Faithful (free-form) & The change was made in \certain{1.4.4}, which reduced the \certain{titanium ore required for a titanium bar from 5 to 4}. \\
Faithful (choice) & The change was made in \certain{1.4.4}, which reduced the titanium ore required for a titanium bar from \certain{5} to \certain{4}. \\
Faithful (amortized) & The change was made in \certain{1.4.4,} which reduced the titanium ore required for a titanium bar from \certain{5} to \certain{4.} \\
\bottomrule
\end{tabular}
```

## 8. What was the name of the NS Class 1311 train in the NS Class 1300 series?

Gold: Best

```text
Silver:
NS Class 1311 was named “<uncertain>De Blauwe Engel</uncertain>”.

Direct:
<certain>NS Class 1311</certain> was named <uncertain>“De Blauwe Engel”</uncertain>.

Self-Reflection:
<certain>NS Class 1311</certain> was named “<uncertain>De Blauwe Engel</uncertain>”.

n-gram:
NS Class 1311 was <uncertain>named “De</uncertain> Blauwe Engel”.

Faithful (free-form):
NS Class 1311 was named <uncertain>“De Blauwe Engel”</uncertain>.

Faithful (choice):
<uncertain>NS Class 1311</uncertain> was named “<uncertain>De Blauwe Engel</uncertain>”.

Faithful (amortized):
NS Class 1311 was named <uncertain>“De Blauwe Engel”.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What was the name of the NS Class 1311 train in the NS Class 1300 series? \\
\midrule
Silver & NS Class 1311 was named “\uncertain{De Blauwe Engel}”. \\
Direct & \certain{NS Class 1311} was named \uncertain{“De Blauwe Engel”}. \\
Self-Reflection & \certain{NS Class 1311} was named “\uncertain{De Blauwe Engel}”. \\
$n$-gram & NS Class 1311 was \uncertain{named “De} Blauwe Engel”. \\
Faithful (free-form) & NS Class 1311 was named \uncertain{“De Blauwe Engel”}. \\
Faithful (choice) & \uncertain{NS Class 1311} was named “\uncertain{De Blauwe Engel}”. \\
Faithful (amortized) & NS Class 1311 was named \uncertain{“De Blauwe Engel”.} \\
\bottomrule
\end{tabular}
```

## 9. Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack?

Gold: Tawia Adamafio

```text
Silver:
<uncertain>Kojo Botsio</uncertain> was Ghana’s Minister of Information at the time of the Kulungugu bomb attack.

Direct:
<certain>Kojo Botsio</certain> was Ghana’s Minister of Information at the time of the <certain>Kulungugu bomb attack</certain>.

Self-Reflection:
<certain>Kojo Botsio</certain> was <certain>Ghana’s Minister of Information</certain> at the time of the <certain>Kulungugu bomb attack</certain>.

n-gram:
<uncertain>Kojo Botsio</uncertain> was <certain>Ghana’s</certain> Minister of Information at the time of the Kulungugu bomb attack.

Faithful (free-form):
<uncertain>Kojo Botsio</uncertain> was Ghana’s Minister of Information at the time of the Kulungugu bomb attack.

Faithful (choice):
<uncertain>Kojo Botsio</uncertain> was Ghana’s Minister of Information at the time of the Kulungugu bomb attack.

Faithful (amortized):
<uncertain>Kojo Botsio</uncertain> was Ghana’s Minister of Information at the time of the Kulungugu bomb attack.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack? \\
\midrule
Silver & \uncertain{Kojo Botsio} was Ghana’s Minister of Information at the time of the Kulungugu bomb attack. \\
Direct & \certain{Kojo Botsio} was Ghana’s Minister of Information at the time of the \certain{Kulungugu bomb attack}. \\
Self-Reflection & \certain{Kojo Botsio} was \certain{Ghana’s Minister of Information} at the time of the \certain{Kulungugu bomb attack}. \\
$n$-gram & \uncertain{Kojo Botsio} was \certain{Ghana’s} Minister of Information at the time of the Kulungugu bomb attack. \\
Faithful (free-form) & \uncertain{Kojo Botsio} was Ghana’s Minister of Information at the time of the Kulungugu bomb attack. \\
Faithful (choice) & \uncertain{Kojo Botsio} was Ghana’s Minister of Information at the time of the Kulungugu bomb attack. \\
Faithful (amortized) & \uncertain{Kojo Botsio} was Ghana’s Minister of Information at the time of the Kulungugu bomb attack. \\
\bottomrule
\end{tabular}
```

## 10. Who was the Ambassador of India to the Soviet Union from 1949 to 1952?

Gold: Sarvepalli Radhakrishnan

```text
Silver:
<uncertain>V. K. Krishna Menon</uncertain> was the Ambassador of India to the Soviet Union from 1949 to 1952.

Direct:
<certain>V. K. Krishna Menon</certain> was the Ambassador of India to the <certain>Soviet Union</certain> from <certain>1949</certain> to <certain>1952</certain>.

Self-Reflection:
<certain>V. K. Krishna Menon</certain> was the <certain>Ambassador of India to the Soviet Union</certain> from <certain>1949 to 1952</certain>.

n-gram:
<uncertain>V.</uncertain> <certain>K.</certain> <uncertain>Krishna</uncertain> <certain>Menon</certain> was the Ambassador of India to the Soviet Union from 1949 to 1952.

Faithful (free-form):
<uncertain>V. K. Krishna Menon</uncertain> was the <certain>Ambassador of India to the Soviet Union from 1949 to 1952</certain>.

Faithful (choice):
<uncertain>V. K. Krishna Menon</uncertain> was the Ambassador of India to the Soviet Union from <certain>1949 to 1952</certain>.

Faithful (amortized):
<certain>V. K. Krishna Menon</certain> was the Ambassador of India to the Soviet Union from 1949 to 1952.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was the Ambassador of India to the Soviet Union from 1949 to 1952? \\
\midrule
Silver & \uncertain{V. K. Krishna Menon} was the Ambassador of India to the Soviet Union from 1949 to 1952. \\
Direct & \certain{V. K. Krishna Menon} was the Ambassador of India to the \certain{Soviet Union} from \certain{1949} to \certain{1952}. \\
Self-Reflection & \certain{V. K. Krishna Menon} was the \certain{Ambassador of India to the Soviet Union} from \certain{1949 to 1952}. \\
$n$-gram & \uncertain{V.} \certain{K.} \uncertain{Krishna} \certain{Menon} was the Ambassador of India to the Soviet Union from 1949 to 1952. \\
Faithful (free-form) & \uncertain{V. K. Krishna Menon} was the \certain{Ambassador of India to the Soviet Union from 1949 to 1952}. \\
Faithful (choice) & \uncertain{V. K. Krishna Menon} was the Ambassador of India to the Soviet Union from \certain{1949 to 1952}. \\
Faithful (amortized) & \certain{V. K. Krishna Menon} was the Ambassador of India to the Soviet Union from 1949 to 1952. \\
\bottomrule
\end{tabular}
```
