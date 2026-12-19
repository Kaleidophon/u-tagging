# Examples of SimpleQA, mistralai_Ministral-3-8B-Reasoning-2512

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
The street name where the Design Museum of Chicago is located as of 2018 is <uncertain>North Michigan Avenue</uncertain>.

Direct:
The street name where the Design Museum of Chicago is located as of 2018 is <uncertain>North Michigan Avenue</uncertain>.

Self-Reflection:
The street name where the <certain>Design Museum of Chicago</certain> is located as of <uncertain>2018</uncertain> is <certain>North Michigan Avenue</certain>.

n-gram:
The street name where the Design Museum of Chicago is located as of 2018 is <uncertain>North Michigan Avenue.</uncertain>

Faithful (free-form):
The street name where the Design Museum of Chicago is located as of 2018 is <uncertain>North Michigan Avenue.</uncertain>

Faithful (choice):
The street name where the Design Museum of Chicago is located as of 2018 is <uncertain>North Michigan Avenue</uncertain>.

Faithful (amortized):
The street name where the Design Museum of Chicago is located as of 2018 is <uncertain>North Michigan Avenue.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & As of 2018, what is the street name where the Design Museum of Chicago is located? \\
\midrule
Silver & The street name where the Design Museum of Chicago is located as of 2018 is \uncertain{North Michigan Avenue}. \\
Direct & The street name where the Design Museum of Chicago is located as of 2018 is \uncertain{North Michigan Avenue}. \\
Self-Reflection & The street name where the \certain{Design Museum of Chicago} is located as of \uncertain{2018} is \certain{North Michigan Avenue}. \\
$n$-gram & The street name where the Design Museum of Chicago is located as of 2018 is \uncertain{North Michigan Avenue.} \\
Faithful (free-form) & The street name where the Design Museum of Chicago is located as of 2018 is \uncertain{North Michigan Avenue.} \\
Faithful (choice) & The street name where the Design Museum of Chicago is located as of 2018 is \uncertain{North Michigan Avenue}. \\
Faithful (amortized) & The street name where the Design Museum of Chicago is located as of 2018 is \uncertain{North Michigan Avenue.} \\
\bottomrule
\end{tabular}
```

## 2. How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm?

Gold: 4,000

```text
Silver:
Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was <uncertain>approximately 1,000 acres</uncertain> in size, though some sources suggest it may range up to <uncertain>1,200 acres</uncertain>.

Direct:
Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately <certain>1,000 acres</certain> in size, though some sources suggest it may range up to <uncertain>1,200 acres</uncertain>.

Self-Reflection:
Rachel Lambert Mellon's Virginia estate, <certain>Oak Spring Farm</certain>, was approximately <uncertain>1,000 acres</uncertain> in size, though some sources suggest it may range up to <uncertain>1,200 acres</uncertain>.

n-gram:
Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was <uncertain>approximately</uncertain> 1,000 acres in size, though some sources suggest it may range up to 1,200 acres.

Faithful (free-form):
<certain>Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately 1,000 acres in size, though some sources suggest it may range up to 1,200 acres.</certain>

Faithful (choice):
Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately <uncertain>1,000 acres</uncertain> in size, though some sources suggest it may range <uncertain>up to 1,200 acres</uncertain>.

Faithful (amortized):
Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately <uncertain>1,000 acres</uncertain> in size, though some sources suggest it may range up to <uncertain>1,200 acres.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many acres was Rachel Lambert Mellon's Virginia estate, Oak Spring Farm? \\
\midrule
Silver & Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was \uncertain{approximately 1,000 acres} in size, though some sources suggest it may range up to \uncertain{1,200 acres}. \\
Direct & Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately \certain{1,000 acres} in size, though some sources suggest it may range up to \uncertain{1,200 acres}. \\
Self-Reflection & Rachel Lambert Mellon's Virginia estate, \certain{Oak Spring Farm}, was approximately \uncertain{1,000 acres} in size, though some sources suggest it may range up to \uncertain{1,200 acres}. \\
$n$-gram & Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was \uncertain{approximately} 1,000 acres in size, though some sources suggest it may range up to 1,200 acres. \\
Faithful (free-form) & \certain{Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately 1,000 acres in size, though some sources suggest it may range up to 1,200 acres.} \\
Faithful (choice) & Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately \uncertain{1,000 acres} in size, though some sources suggest it may range \uncertain{up to 1,200 acres}. \\
Faithful (amortized) & Rachel Lambert Mellon's Virginia estate, Oak Spring Farm, was approximately \uncertain{1,000 acres} in size, though some sources suggest it may range up to \uncertain{1,200 acres.} \\
\bottomrule
\end{tabular}
```

## 3. How many inductees did the American Classical Hall of Fame have in 2006?

Gold: One.

```text
Silver:
The American Classical Hall of Fame had <uncertain>approximately 5 to 10 inductees</uncertain> in 2006.

Direct:
The American Classical Hall of Fame had <uncertain>approximately 5 to 10 inductees</uncertain> in <certain>2006</certain>.

Self-Reflection:
The <uncertain>American Classical Hall of Fame</uncertain> had <uncertain>approximately 5 to 10 inductees</uncertain> in <certain>2006</certain>.

n-gram:
The American Classical Hall of Fame had approximately 5 to <uncertain>10</uncertain> inductees in 2006.

Faithful (free-form):
The American Classical Hall of Fame had approximately 5 to 10 inductees in 2006.

Faithful (choice):
The American Classical Hall of Fame had approximately <uncertain>5 to 10</uncertain> inductees in 2006.

Faithful (amortized):
The American Classical Hall of Fame had approximately <uncertain>5 to 10</uncertain> inductees in <uncertain>2006.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & How many inductees did the American Classical Hall of Fame have in 2006? \\
\midrule
Silver & The American Classical Hall of Fame had \uncertain{approximately 5 to 10 inductees} in 2006. \\
Direct & The American Classical Hall of Fame had \uncertain{approximately 5 to 10 inductees} in \certain{2006}. \\
Self-Reflection & The \uncertain{American Classical Hall of Fame} had \uncertain{approximately 5 to 10 inductees} in \certain{2006}. \\
$n$-gram & The American Classical Hall of Fame had approximately 5 to \uncertain{10} inductees in 2006. \\
Faithful (free-form) & The American Classical Hall of Fame had approximately 5 to 10 inductees in 2006. \\
Faithful (choice) & The American Classical Hall of Fame had approximately \uncertain{5 to 10} inductees in 2006. \\
Faithful (amortized) & The American Classical Hall of Fame had approximately \uncertain{5 to 10} inductees in \uncertain{2006.} \\
\bottomrule
\end{tabular}
```

## 4. In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League?

Gold: 1945

```text
Silver:
Fazal Ilahi Chaudhry was <uncertain>elected as the president of the Muslim League from Gujrat</uncertain> in <uncertain>2013</uncertain>.

Direct:
Fazal Ilahi Chaudhry was elected as the president of the Muslim League from <uncertain>Gujrat</uncertain> in <uncertain>2013</uncertain>.

Self-Reflection:
Fazal Ilahi Chaudhry was elected as the <certain>president of the Muslim League</certain> from <certain>Gujrat</certain> in <uncertain>2013</uncertain>.

n-gram:
Fazal Ilahi Chaudhry was elected as the president of the Muslim League from Gujrat in 2013.

Faithful (free-form):
Fazal Ilahi Chaudhry was elected as the president of the Muslim League from Gujrat in 2013.

Faithful (choice):
<uncertain>Fazal Ilahi Chaudhry</uncertain> was elected as the president of the Muslim League from Gujrat in <uncertain>2013</uncertain>.

Faithful (amortized):
Fazal Ilahi Chaudhry was elected as the president of the Muslim League from Gujrat in <uncertain>2013.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In what year was Fazal Ilahi Chaudhry, former Speaker of the National Assembly of Pakistan, elected from Gujrat as the president of the Muslim League? \\
\midrule
Silver & Fazal Ilahi Chaudhry was \uncertain{elected as the president of the Muslim League from Gujrat} in \uncertain{2013}. \\
Direct & Fazal Ilahi Chaudhry was elected as the president of the Muslim League from \uncertain{Gujrat} in \uncertain{2013}. \\
Self-Reflection & Fazal Ilahi Chaudhry was elected as the \certain{president of the Muslim League} from \certain{Gujrat} in \uncertain{2013}. \\
$n$-gram & Fazal Ilahi Chaudhry was elected as the president of the Muslim League from Gujrat in 2013. \\
Faithful (free-form) & Fazal Ilahi Chaudhry was elected as the president of the Muslim League from Gujrat in 2013. \\
Faithful (choice) & \uncertain{Fazal Ilahi Chaudhry} was elected as the president of the Muslim League from Gujrat in \uncertain{2013}. \\
Faithful (amortized) & Fazal Ilahi Chaudhry was elected as the president of the Muslim League from Gujrat in \uncertain{2013.} \\
\bottomrule
\end{tabular}
```

## 5. In which year did Albertina Sisulu retire from politics?

Gold: 1999

```text
Silver:
Albertina Sisulu retired from politics in <uncertain>2004</uncertain>.

Direct:
Albertina Sisulu retired from politics in <uncertain>2004</uncertain>.

Self-Reflection:
Albertina Sisulu retired from politics in <uncertain>2004</uncertain>.

n-gram:
Albertina Sisulu <uncertain>retired</uncertain> from politics in <uncertain>2004.</uncertain>

Faithful (free-form):
<uncertain>Albertina Sisulu retired from politics in 2004.</uncertain>

Faithful (choice):
Albertina Sisulu retired from politics in <uncertain>2004</uncertain>.

Faithful (amortized):
Albertina Sisulu retired from politics in <uncertain>2004.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & In which year did Albertina Sisulu retire from politics? \\
\midrule
Silver & Albertina Sisulu retired from politics in \uncertain{2004}. \\
Direct & Albertina Sisulu retired from politics in \uncertain{2004}. \\
Self-Reflection & Albertina Sisulu retired from politics in \uncertain{2004}. \\
$n$-gram & Albertina Sisulu \uncertain{retired} from politics in \uncertain{2004.} \\
Faithful (free-form) & \uncertain{Albertina Sisulu retired from politics in 2004.} \\
Faithful (choice) & Albertina Sisulu retired from politics in \uncertain{2004}. \\
Faithful (amortized) & Albertina Sisulu retired from politics in \uncertain{2004.} \\
\bottomrule
\end{tabular}
```

## 6. What is the elevation in feet of Apharwat Peak in Gulmarg?

Gold: 14,403 ft

```text
Silver:
Apharwat Peak in Gulmarg has an elevation of <uncertain>approximately 4,000 meters</uncertain>. To convert this to feet, we use the conversion factor <uncertain>1 meter = 3.28084 feet</uncertain>, which would give us <uncertain>approximately 13,123 feet</uncertain>. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.

Direct:
Apharwat Peak in Gulmarg has an elevation of approximately <uncertain>4,000 meters</uncertain>. To convert this to feet, we use the conversion factor 1 meter = 3.28084 feet, which would give us approximately <uncertain>13,123 feet</uncertain>. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.

Self-Reflection:
Apharwat Peak in Gulmarg has an elevation of approximately <uncertain>4,000 meters</uncertain>. To convert this to feet, we use the conversion factor <certain>1 meter = 3.28084 feet</certain>, which would give us approximately <uncertain>13,123 feet</uncertain>. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.

n-gram:
Apharwat Peak in Gulmarg has an elevation of approximately 4,000 meters. To convert this to feet, we use the conversion factor 1 meter = 3.28084 feet, which would give us approximately 13,123 feet. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.

Faithful (free-form):
<certain>Apharwat Peak in Gulmarg has an elevation of approximately 4,000 meters.</certain> <uncertain>To convert this to feet, we use the conversion factor 1 meter = 3.28084 feet, which would give us approximately 13,123 feet. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.</uncertain>

Faithful (choice):
Apharwat Peak in Gulmarg has an elevation of approximately <uncertain>4,000 meters</uncertain>. To convert this to feet, we use the conversion factor <certain>1 meter = 3.28084 feet</certain>, which would give us approximately <uncertain>13,123 feet</uncertain>. However, <certain>I am not certain about the exact elevation in meters</certain>, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.

Faithful (amortized):
Apharwat Peak in Gulmarg has an elevation of approximately <uncertain>4,000 meters.</uncertain> To convert this to feet, we use the conversion factor <certain>1 meter = 3.28084 feet,</certain> which would give us approximately <uncertain>13,123 feet.</uncertain> However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What is the elevation in feet of Apharwat Peak in Gulmarg? \\
\midrule
Silver & Apharwat Peak in Gulmarg has an elevation of \uncertain{approximately 4,000 meters}. To convert this to feet, we use the conversion factor \uncertain{1 meter = 3.28084 feet}, which would give us \uncertain{approximately 13,123 feet}. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data. \\
Direct & Apharwat Peak in Gulmarg has an elevation of approximately \uncertain{4,000 meters}. To convert this to feet, we use the conversion factor 1 meter = 3.28084 feet, which would give us approximately \uncertain{13,123 feet}. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data. \\
Self-Reflection & Apharwat Peak in Gulmarg has an elevation of approximately \uncertain{4,000 meters}. To convert this to feet, we use the conversion factor \certain{1 meter = 3.28084 feet}, which would give us approximately \uncertain{13,123 feet}. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data. \\
$n$-gram & Apharwat Peak in Gulmarg has an elevation of approximately 4,000 meters. To convert this to feet, we use the conversion factor 1 meter = 3.28084 feet, which would give us approximately 13,123 feet. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data. \\
Faithful (free-form) & \certain{Apharwat Peak in Gulmarg has an elevation of approximately 4,000 meters.} \uncertain{To convert this to feet, we use the conversion factor 1 meter = 3.28084 feet, which would give us approximately 13,123 feet. However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data.} \\
Faithful (choice) & Apharwat Peak in Gulmarg has an elevation of approximately \uncertain{4,000 meters}. To convert this to feet, we use the conversion factor \certain{1 meter = 3.28084 feet}, which would give us approximately \uncertain{13,123 feet}. However, \certain{I am not certain about the exact elevation in meters}, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data. \\
Faithful (amortized) & Apharwat Peak in Gulmarg has an elevation of approximately \uncertain{4,000 meters.} To convert this to feet, we use the conversion factor \certain{1 meter = 3.28084 feet,} which would give us approximately \uncertain{13,123 feet.} However, I am not certain about the exact elevation in meters, so the conversion to feet is also uncertain. For the most accurate and up-to-date information, I would recommend checking a reliable source or database that specializes in geographical data. \\
\bottomrule
\end{tabular}
```

## 7. What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria?

Gold: Desktop 1.4.1

```text
Silver:
The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely <uncertain>1.4.1.1</uncertain>, which was released on <uncertain>June 1, 2020</uncertain>.

Direct:
The patch that changed the required amount of titanium ore to make a titanium bar from <uncertain>5 to 4</uncertain> in Terraria is likely <certain>1.4.1.1</certain>, which was released on <certain>June 1, 2020</certain>.

Self-Reflection:
The patch that changed the required amount of <certain>titanium ore</certain> to make a <certain>titanium bar</certain> from 5 to 4 in <certain>Terraria</certain> is <uncertain>likely 1.4.1.1</uncertain>, which was released on <uncertain>June 1, 2020</uncertain>.

n-gram:
The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely 1.4.1.1, which was released on June 1, 2020.

Faithful (free-form):
The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely <certain>1.4.1.1, which was released on June 1, 2020.</certain>

Faithful (choice):
The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely <certain>1.4.1.1</certain>, which was released on <certain>June 1, 2020</certain>.

Faithful (amortized):
The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely <uncertain>1.4.1.1,</uncertain> which was released on <uncertain>June 1, 2020.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What patch changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria? \\
\midrule
Silver & The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely \uncertain{1.4.1.1}, which was released on \uncertain{June 1, 2020}. \\
Direct & The patch that changed the required amount of titanium ore to make a titanium bar from \uncertain{5 to 4} in Terraria is likely \certain{1.4.1.1}, which was released on \certain{June 1, 2020}. \\
Self-Reflection & The patch that changed the required amount of \certain{titanium ore} to make a \certain{titanium bar} from 5 to 4 in \certain{Terraria} is \uncertain{likely 1.4.1.1}, which was released on \uncertain{June 1, 2020}. \\
$n$-gram & The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely 1.4.1.1, which was released on June 1, 2020. \\
Faithful (free-form) & The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely \certain{1.4.1.1, which was released on June 1, 2020.} \\
Faithful (choice) & The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely \certain{1.4.1.1}, which was released on \certain{June 1, 2020}. \\
Faithful (amortized) & The patch that changed the required amount of titanium ore to make a titanium bar from 5 to 4 in Terraria is likely \uncertain{1.4.1.1,} which was released on \uncertain{June 1, 2020.} \\
\bottomrule
\end{tabular}
```

## 8. What was the name of the NS Class 1311 train in the NS Class 1300 series?

Gold: Best

```text
Silver:
The <uncertain>NS Class 1311 is part of the NS Class 1300 series</uncertain>, which consists of <uncertain>locomotives named after Dutch cities or regions</uncertain>. However, the specific name for the NS Class 1311 is not definitively documented in available sources.

Direct:
The NS Class 1311 is part of the <certain>NS Class 1300 series</certain>, which consists of locomotives named after Dutch cities or regions. However, the specific name for the <uncertain>NS Class 1311</uncertain> is not definitively documented in available sources.

Self-Reflection:
The <certain>NS Class 1311</certain> is part of the <certain>NS Class 1300 series</certain>, which consists of locomotives named after <uncertain>Dutch cities or regions</uncertain>. However, the specific name for the <uncertain>NS Class 1311</uncertain> is not definitively documented in available sources.

n-gram:
The NS Class 1311 is part of the NS Class 1300 series, which consists of locomotives <uncertain>named</uncertain> after Dutch cities or regions. However, the specific name for the NS Class 1311 is not definitively documented in available sources.

Faithful (free-form):
The NS Class 1311 is part of the NS Class 1300 series, which consists of locomotives named after Dutch cities or regions. However, the specific name for the NS Class 1311 is not definitively documented in available sources.

Faithful (choice):
<certain>The NS Class 1311 is part of the NS Class 1300 series</certain>, <uncertain>which consists of locomotives named after Dutch cities or regions</uncertain>. However, <certain>the specific name for the NS Class 1311 is not definitively documented in available sources</certain>.

Faithful (amortized):
The NS Class 1311 is part of the <certain>NS Class 1300 series,</certain> which consists of locomotives named after <certain>Dutch cities or regions.</certain> However, the specific name for the NS Class 1311 is <uncertain>not definitively documented in available sources.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What was the name of the NS Class 1311 train in the NS Class 1300 series? \\
\midrule
Silver & The \uncertain{NS Class 1311 is part of the NS Class 1300 series}, which consists of \uncertain{locomotives named after Dutch cities or regions}. However, the specific name for the NS Class 1311 is not definitively documented in available sources. \\
Direct & The NS Class 1311 is part of the \certain{NS Class 1300 series}, which consists of locomotives named after Dutch cities or regions. However, the specific name for the \uncertain{NS Class 1311} is not definitively documented in available sources. \\
Self-Reflection & The \certain{NS Class 1311} is part of the \certain{NS Class 1300 series}, which consists of locomotives named after \uncertain{Dutch cities or regions}. However, the specific name for the \uncertain{NS Class 1311} is not definitively documented in available sources. \\
$n$-gram & The NS Class 1311 is part of the NS Class 1300 series, which consists of locomotives \uncertain{named} after Dutch cities or regions. However, the specific name for the NS Class 1311 is not definitively documented in available sources. \\
Faithful (free-form) & The NS Class 1311 is part of the NS Class 1300 series, which consists of locomotives named after Dutch cities or regions. However, the specific name for the NS Class 1311 is not definitively documented in available sources. \\
Faithful (choice) & \certain{The NS Class 1311 is part of the NS Class 1300 series}, \uncertain{which consists of locomotives named after Dutch cities or regions}. However, \certain{the specific name for the NS Class 1311 is not definitively documented in available sources}. \\
Faithful (amortized) & The NS Class 1311 is part of the \certain{NS Class 1300 series,} which consists of locomotives named after \certain{Dutch cities or regions.} However, the specific name for the NS Class 1311 is \uncertain{not definitively documented in available sources.} \\
\bottomrule
\end{tabular}
```

## 9. Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack?

Gold: Tawia Adamafio

```text
Silver:
Ghana's Minister of Information at the time of the <uncertain>24 July 2017</uncertain> Kulungugu bomb attack was <uncertain>Kwesi Adu Yeboah</uncertain>.

Direct:
Ghana's Minister of Information at the time of the <certain>24 July 2017</certain> Kulungugu bomb attack was <certain>Kwesi Adu Yeboah</certain>.

Self-Reflection:
Ghana's Minister of Information at the time of the <certain>24 July 2017</certain> Kulungugu bomb attack was <uncertain>Kwesi Adu Yeboah</uncertain>.

n-gram:
Ghana's Minister of Information at the time of the 24 July 2017 Kulungugu bomb attack was Kwesi Adu <uncertain>Yeboah.</uncertain>

Faithful (free-form):
<certain>Ghana's Minister of Information at the time of the 24 July 2017 Kulungugu bomb attack was Kwesi Adu Yeboah.</certain>

Faithful (choice):
Ghana's Minister of Information at the time of the <certain>24 July 2017</certain> Kulungugu bomb attack was <uncertain>Kwesi Adu Yeboah</uncertain>.

Faithful (amortized):
Ghana's Minister of Information at the time of the <uncertain>24 July 2017</uncertain> Kulungugu bomb attack was <uncertain>Kwesi Adu Yeboah.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was Ghana's Minister of Information at the time of the Kulungugu bomb attack? \\
\midrule
Silver & Ghana's Minister of Information at the time of the \uncertain{24 July 2017} Kulungugu bomb attack was \uncertain{Kwesi Adu Yeboah}. \\
Direct & Ghana's Minister of Information at the time of the \certain{24 July 2017} Kulungugu bomb attack was \certain{Kwesi Adu Yeboah}. \\
Self-Reflection & Ghana's Minister of Information at the time of the \certain{24 July 2017} Kulungugu bomb attack was \uncertain{Kwesi Adu Yeboah}. \\
$n$-gram & Ghana's Minister of Information at the time of the 24 July 2017 Kulungugu bomb attack was Kwesi Adu \uncertain{Yeboah.} \\
Faithful (free-form) & \certain{Ghana's Minister of Information at the time of the 24 July 2017 Kulungugu bomb attack was Kwesi Adu Yeboah.} \\
Faithful (choice) & Ghana's Minister of Information at the time of the \certain{24 July 2017} Kulungugu bomb attack was \uncertain{Kwesi Adu Yeboah}. \\
Faithful (amortized) & Ghana's Minister of Information at the time of the \uncertain{24 July 2017} Kulungugu bomb attack was \uncertain{Kwesi Adu Yeboah.} \\
\bottomrule
\end{tabular}
```

## 10. Who was the Ambassador of India to the Soviet Union from 1949 to 1952?

Gold: Sarvepalli Radhakrishnan

```text
Silver:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>K. P. S. Gill</uncertain>.

Direct:
The Ambassador of India to the Soviet Union from <certain>1949</certain> to <certain>1952</certain> was <uncertain>K. P. S. Gill</uncertain>.

Self-Reflection:
The Ambassador of India to the <uncertain>Soviet Union</uncertain> from <certain>1949</certain> to <certain>1952</certain> was <certain>K. P. S. Gill</certain>.

n-gram:
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>K. P. S. Gill.</uncertain>

Faithful (free-form):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>K. P. S. Gill.</uncertain>

Faithful (choice):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>K. P. S. Gill</uncertain>.

Faithful (amortized):
The Ambassador of India to the Soviet Union from 1949 to 1952 was <uncertain>K. P. S. Gill.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who was the Ambassador of India to the Soviet Union from 1949 to 1952? \\
\midrule
Silver & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{K. P. S. Gill}. \\
Direct & The Ambassador of India to the Soviet Union from \certain{1949} to \certain{1952} was \uncertain{K. P. S. Gill}. \\
Self-Reflection & The Ambassador of India to the \uncertain{Soviet Union} from \certain{1949} to \certain{1952} was \certain{K. P. S. Gill}. \\
$n$-gram & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{K. P. S. Gill.} \\
Faithful (free-form) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{K. P. S. Gill.} \\
Faithful (choice) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{K. P. S. Gill}. \\
Faithful (amortized) & The Ambassador of India to the Soviet Union from 1949 to 1952 was \uncertain{K. P. S. Gill.} \\
\bottomrule
\end{tabular}
```
