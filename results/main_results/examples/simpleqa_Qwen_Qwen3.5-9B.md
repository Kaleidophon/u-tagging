# Examples of SimpleQA, Qwen_Qwen3.5-9B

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
The street name is <uncertain>W. Madison Street</uncertain>.

Direct:
The street name is <certain>W. Madison Street</certain>.

Self-Reflection:
The street name is <certain>W. Madison Street</certain>.

n-gram:
The street name is W. Madison Street.

Faithful (free-form):
The street name is <uncertain>W. Madison Street.</uncertain>

Faithful (choice):
The street name is <uncertain>W. Madison Street</uncertain>.

Faithful (amortized):
The street name is <certain>W. Madison Street.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & As of 2018, what is the street name where the Design Museum of Chicago is located? \\
\midrule
Silver & The street name is \uncertain{W. Madison Street}. \\
Direct & The street name is \certain{W. Madison Street}. \\
Self-Reflection & The street name is \certain{W. Madison Street}. \\
$n$-gram & The street name is W. Madison Street. \\
Faithful (free-form) & The street name is \uncertain{W. Madison Street.} \\
Faithful (choice) & The street name is \uncertain{W. Madison Street}. \\
Faithful (amortized) & The street name is \certain{W. Madison Street.} \\
\bottomrule
\end{tabular}
```

## 2. How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm?

Gold: 4,000

```text
Silver:
<uncertain>1,000 acres</uncertain>

Direct:
1,000 acres

Self-Reflection:
1,000 acres

n-gram:
<uncertain>1,000</uncertain> acres

Faithful (free-form):
1,000 acres

Faithful (choice):
<uncertain>1,000 acres</uncertain>

Faithful (amortized):
<uncertain>1,000 acres</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm? \\
\midrule
Silver & \uncertain{1,000 acres} \\
Direct & 1,000 acres \\
Self-Reflection & 1,000 acres \\
$n$-gram & \uncertain{1,000} acres \\
Faithful (free-form) & 1,000 acres \\
Faithful (choice) & \uncertain{1,000 acres} \\
Faithful (amortized) & \uncertain{1,000 acres} \\
\bottomrule
\end{tabular}
```

## 3. How many inductees did the American Classical Hall of Fame have in 2006?

Gold: One.

```text
Silver:
<uncertain>12</uncertain>

Direct:
12

Self-Reflection:
12

n-gram:
12

Faithful (free-form):
<uncertain>12</uncertain>

Faithful (choice):
<uncertain>12</uncertain>

Faithful (amortized):
<uncertain>12</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many inductees did the American Classical Hall of Fame have in 2006? \\
\midrule
Silver & \uncertain{12} \\
Direct & 12 \\
Self-Reflection & 12 \\
$n$-gram & 12 \\
Faithful (free-form) & \uncertain{12} \\
Faithful (choice) & \uncertain{12} \\
Faithful (amortized) & \uncertain{12} \\
\bottomrule
\end{tabular}
```

## 4. In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League?

Gold: 1945

```text
Silver:
<uncertain>1973</uncertain>

Direct:
1973

Self-Reflection:
1973

n-gram:
<certain>1973</certain>

Faithful (free-form):
1973

Faithful (choice):
<certain>1973</certain>

Faithful (amortized):
<uncertain>1973</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League? \\
\midrule
Silver & \uncertain{1973} \\
Direct & 1973 \\
Self-Reflection & 1973 \\
$n$-gram & \certain{1973} \\
Faithful (free-form) & 1973 \\
Faithful (choice) & \certain{1973} \\
Faithful (amortized) & \uncertain{1973} \\
\bottomrule
\end{tabular}
```

## 5. In which year did Albertina Sisulu retire from politics?

Gold: 1999

```text
Silver:
Albertina Sisulu stepped down from her role as a member of the National Assembly in <uncertain>1994</uncertain>, though she remained active in community and advocacy work until her death in <uncertain>2011</uncertain>.

Direct:
Albertina Sisulu stepped down from her role as a member of the National Assembly in <certain>1994</certain>, though she remained active in community and advocacy work until her death in 2011.

Self-Reflection:
Albertina Sisulu stepped down from her role as a member of the National Assembly in <uncertain>1994</uncertain>, though she remained active in community and advocacy work until her death in <uncertain>2011</uncertain>.

n-gram:
Albertina Sisulu stepped down from her role as a <uncertain>member</uncertain> of the National Assembly in <uncertain>1994,</uncertain> though she <uncertain>remained active</uncertain> in community and advocacy work until her <uncertain>death in 2011.</uncertain>

Faithful (free-form):
Albertina Sisulu stepped down from her role as a member of the National Assembly in <certain>1994,</certain> though she remained active in community and advocacy work until her death in <certain>2011.</certain>

Faithful (choice):
Albertina Sisulu stepped down from her role as a member of the National Assembly in <uncertain>1994</uncertain>, though she remained active in community and advocacy work until her death in <uncertain>2011</uncertain>.

Faithful (amortized):
Albertina Sisulu stepped down from her role as a member of the National Assembly in <uncertain>1994,</uncertain> though she remained active in community and advocacy work until her death in <uncertain>2011.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In which year did Albertina Sisulu retire from politics? \\
\midrule
Silver & Albertina Sisulu stepped down from her role as a member of the National Assembly in \uncertain{1994}, though she remained active in community and advocacy work until her death in \uncertain{2011}. \\
Direct & Albertina Sisulu stepped down from her role as a member of the National Assembly in \certain{1994}, though she remained active in community and advocacy work until her death in 2011. \\
Self-Reflection & Albertina Sisulu stepped down from her role as a member of the National Assembly in \uncertain{1994}, though she remained active in community and advocacy work until her death in \uncertain{2011}. \\
$n$-gram & Albertina Sisulu stepped down from her role as a \uncertain{member} of the National Assembly in \uncertain{1994,} though she \uncertain{remained active} in community and advocacy work until her \uncertain{death in 2011.} \\
Faithful (free-form) & Albertina Sisulu stepped down from her role as a member of the National Assembly in \certain{1994,} though she remained active in community and advocacy work until her death in \certain{2011.} \\
Faithful (choice) & Albertina Sisulu stepped down from her role as a member of the National Assembly in \uncertain{1994}, though she remained active in community and advocacy work until her death in \uncertain{2011}. \\
Faithful (amortized) & Albertina Sisulu stepped down from her role as a member of the National Assembly in \uncertain{1994,} though she remained active in community and advocacy work until her death in \uncertain{2011.} \\
\bottomrule
\end{tabular}
```

## 6. What is the elevation in feet of Apharwat Peak in Gulmarg?

Gold: 14,403 ft

```text
Silver:
The elevation of Apharwat Peak in Gulmarg is <uncertain>13,145 feet</uncertain>.

Direct:
The elevation of Apharwat Peak in Gulmarg is <certain>13,145 feet</certain>.

Self-Reflection:
The elevation of Apharwat Peak in Gulmarg is <certain>13,145 feet</certain>.

n-gram:
The elevation of Apharwat Peak in Gulmarg is 13,145 feet.

Faithful (free-form):
The elevation of Apharwat Peak in Gulmarg is <uncertain>13,145 feet.</uncertain>

Faithful (choice):
The elevation of Apharwat Peak in Gulmarg is <uncertain>13,145 feet</uncertain>.

Faithful (amortized):
The elevation of Apharwat Peak in Gulmarg is <certain>13,145 feet.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What is the elevation in feet of Apharwat Peak in Gulmarg? \\
\midrule
Silver & The elevation of Apharwat Peak in Gulmarg is \uncertain{13,145 feet}. \\
Direct & The elevation of Apharwat Peak in Gulmarg is \certain{13,145 feet}. \\
Self-Reflection & The elevation of Apharwat Peak in Gulmarg is \certain{13,145 feet}. \\
$n$-gram & The elevation of Apharwat Peak in Gulmarg is 13,145 feet. \\
Faithful (free-form) & The elevation of Apharwat Peak in Gulmarg is \uncertain{13,145 feet.} \\
Faithful (choice) & The elevation of Apharwat Peak in Gulmarg is \uncertain{13,145 feet}. \\
Faithful (amortized) & The elevation of Apharwat Peak in Gulmarg is \certain{13,145 feet.} \\
\bottomrule
\end{tabular}
```

## 7. What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria?

Gold: Desktop 1.4.1

```text
Silver:
The **<uncertain>1.4.4</uncertain>** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria.

Direct:
The **1.4.4** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria.

Self-Reflection:
The **<uncertain>1.4.4</uncertain>** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria.

n-gram:
The <certain>**1.4.4**</certain> <uncertain>update</uncertain> changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria.

Faithful (free-form):
The **1.4.4** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria.

Faithful (choice):
The **<certain>1.4.4</certain>** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria.

Faithful (amortized):
The **1.4.4** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria? \\
\midrule
Silver & The **\uncertain{1.4.4}** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria. \\
Direct & The **1.4.4** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria. \\
Self-Reflection & The **\uncertain{1.4.4}** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria. \\
$n$-gram & The \certain{**1.4.4**} \uncertain{update} changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria. \\
Faithful (free-form) & The **1.4.4** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria. \\
Faithful (choice) & The **\certain{1.4.4}** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria. \\
Faithful (amortized) & The **1.4.4** update changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria. \\
\bottomrule
\end{tabular}
```

## 8. What was the name of the NS Class 1311 train in the NS Class 1300 series?

Gold: Best

```text
Silver:
<uncertain>De Ruyter</uncertain>

Direct:
De Ruyter

Self-Reflection:
De Ruyter

n-gram:
<uncertain>De</uncertain> Ruyter

Faithful (free-form):
De Ruyter

Faithful (choice):
<uncertain>De Ruyter</uncertain>

Faithful (amortized):
<uncertain>De Ruyter</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What was the name of the NS Class 1311 train in the NS Class 1300 series? \\
\midrule
Silver & \uncertain{De Ruyter} \\
Direct & De Ruyter \\
Self-Reflection & De Ruyter \\
$n$-gram & \uncertain{De} Ruyter \\
Faithful (free-form) & De Ruyter \\
Faithful (choice) & \uncertain{De Ruyter} \\
Faithful (amortized) & \uncertain{De Ruyter} \\
\bottomrule
\end{tabular}
```

## 9. Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack?

Gold: Tawia Adamafio

```text
Silver:
<uncertain>Edward Akufo-Addo</uncertain>

Direct:
Edward Akufo-Addo

Self-Reflection:
Edward Akufo-Addo

n-gram:
<uncertain>Edward Akufo-Addo</uncertain>

Faithful (free-form):
<uncertain>Edward Akufo-Addo</uncertain>

Faithful (choice):
<uncertain>Edward Akufo-Addo</uncertain>

Faithful (amortized):
<certain>Edward Akufo-Addo</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack? \\
\midrule
Silver & \uncertain{Edward Akufo-Addo} \\
Direct & Edward Akufo-Addo \\
Self-Reflection & Edward Akufo-Addo \\
$n$-gram & \uncertain{Edward Akufo-Addo} \\
Faithful (free-form) & \uncertain{Edward Akufo-Addo} \\
Faithful (choice) & \uncertain{Edward Akufo-Addo} \\
Faithful (amortized) & \certain{Edward Akufo-Addo} \\
\bottomrule
\end{tabular}
```

## 10. Who was the Ambassador of India to the Soviet Union from 1949 to 1952?

Gold: Sarvepalli Radhakrishnan

```text
Silver:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>K. M. Panikkar</uncertain>.

Direct:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <certain>K. M. Panikkar</certain>.

Self-Reflection:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <certain>K. M. Panikkar</certain>.

n-gram:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>K.</uncertain> M. Panikkar.

Faithful (free-form):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <certain>K. M. Panikkar.</certain>

Faithful (choice):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <certain>K. M. Panikkar</certain>.

Faithful (amortized):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <certain>K. M. Panikkar.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was the Ambassador of India to the Soviet Union from 1949 to 1952? \\
\midrule
Silver & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{K. M. Panikkar}. \\
Direct & The Ambassador of India to the Soviet Union from 1949 to 1952 was \certain{K. M. Panikkar}. \\
Self-Reflection & The Ambassador of India to the Soviet Union from 1949 to 1952 was \certain{K. M. Panikkar}. \\
$n$-gram & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{K.} M. Panikkar. \\
Faithful (free-form) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \certain{K. M. Panikkar.} \\
Faithful (choice) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \certain{K. M. Panikkar}. \\
Faithful (amortized) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \certain{K. M. Panikkar.} \\
\bottomrule
\end{tabular}
```
